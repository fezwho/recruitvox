// What counts as a moment to check. These numbers go easy on people who look around while they
// think: a person has to watch every moment, so a few clear ones help more than many weak ones.
const SIDEWAYS = 28 // degrees from where this person normally looks
const DOWN = 20
const UP = 30
const SHORT_LOOK = 1000 // milliseconds, like all times here
const LONG_LOOK = 5000
// Reading notes means looking at one place again and again. Thinking people look all over.
const SAME_PLACE = 15 // degrees
const REPEATS = 4
const REPEATS_WITHIN = 60_000
const NO_FACE = 3000
const ANOTHER_FACE = 2000
const LEFT_PAGE = 2000
// A blink or one bad picture doesn't end a moment.
const GAP = 800
// Pictures to look at before we know how someone normally looks at their screen.
const ENOUGH = 15

export type MomentKind = 'looked_away' | 'same_place' | 'no_face' | 'another_face' | 'left_page'
export type Moment = { kind: MomentKind; start: number; end: number }

/** Degrees. Sideways grows to one side, down grows towards the desk. */
export type Direction = { sideways: number; down: number }
export type Sample = { time: number; onPage: boolean; faces: number; looking: Direction | null }

type Spell = { start: number; end: number }

/** Turns a few pictures a second into moments that a person should check. */
export class MomentFinder {
  private readonly sideways: number[] = []
  private readonly down: number[] = []
  private readonly spells = new Map<MomentKind, Spell>()
  private place: Direction[] = []
  private looks: (Spell & Direction)[] = []

  /** Answers the moments that just ended. */
  add({ time, onPage, faces, looking }: Sample): Moment[] {
    const away = onPage && looking ? this.awayFromNormal(looking) : null
    if (away) this.place.push(away)
    return [
      ...this.follow('left_page', !onPage, time, LEFT_PAGE),
      ...this.follow('no_face', onPage && faces === 0, time, NO_FACE),
      ...this.follow('another_face', onPage && faces > 1, time, ANOTHER_FACE),
      ...this.follow('looked_away', away !== null, time, LONG_LOOK),
    ]
  }

  /** The call is over, so whatever is still going on ends now. */
  finish(): Moment[] {
    return this.add({ time: Infinity, onPage: true, faces: 1, looking: null })
  }

  /** Everyone sits and looks differently, so the middle of all pictures so far is "normal". */
  private awayFromNormal({ sideways, down }: Direction): Direction | null {
    insert(this.sideways, sideways)
    insert(this.down, down)
    if (this.down.length < ENOUGH) return null
    const normal = middle(this.sideways)
    const from = { sideways: sideways - normal, down: down - middle(this.down) }
    // The camera (0) sits on the screen, so everything between it and "normal" is the screen too.
    const besideScreen =
      sideways > Math.max(normal, 0) + SIDEWAYS || sideways < Math.min(normal, 0) - SIDEWAYS
    return besideScreen || from.down > DOWN || from.down < -UP ? from : null
  }

  private follow(kind: MomentKind, active: boolean, time: number, long: number): Moment[] {
    const spell = this.spells.get(kind)
    if (active) {
      // Without a limit on the time since the last picture, because browsers slow this down to
      // one a second while another tab is open.
      this.spells.set(kind, { start: spell?.start ?? time, end: time })
      return []
    }
    if (!spell || time - spell.end <= GAP) return []
    this.spells.delete(kind)
    return this.ended(kind, spell, long)
  }

  private ended(kind: MomentKind, spell: Spell, long: number): Moment[] {
    const lasted = spell.end - spell.start
    if (kind !== 'looked_away') return lasted >= long ? [{ kind, ...spell }] : []
    const place = { sideways: average(this.place, 'sideways'), down: average(this.place, 'down') }
    this.place = []
    if (lasted >= long) return [{ kind, ...spell }]
    return lasted >= SHORT_LOOK ? this.samePlace({ ...spell, ...place }) : []
  }

  private samePlace(look: Spell & Direction): Moment[] {
    this.looks = this.looks.filter(({ start }) => look.end - start <= REPEATS_WITHIN)
    this.looks.push(look)
    const near = this.looks.filter(
      ({ sideways, down }) => Math.hypot(sideways - look.sideways, down - look.down) <= SAME_PLACE,
    )
    if (near.length < REPEATS) return []
    this.looks = []
    return [{ kind: 'same_place', start: near[0].start, end: look.end }]
  }
}

/** Keeps the list sorted, so that its middle is quick to find. */
function insert(sorted: number[], value: number) {
  let low = 0
  let high = sorted.length
  while (low < high) {
    const half = (low + high) >> 1
    if (sorted[half] < value) low = half + 1
    else high = half
  }
  sorted.splice(low, 0, value)
}

const middle = (sorted: number[]) => sorted[sorted.length >> 1]
const average = (places: Direction[], side: keyof Direction) =>
  places.reduce((sum, place) => sum + place[side], 0) / places.length
