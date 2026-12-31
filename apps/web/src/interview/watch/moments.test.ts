import { expect, test } from 'vitest'
import page from '../../../index.html?raw'
import { MomentFinder, type Moment, type Sample } from './moments'

const SCREEN = { sideways: 4, down: 9 } // nobody sits exactly in front of the camera
type Scene = [seconds: number, what?: Partial<Sample>, every?: number]

const at = (sideways: number, down = 0): Partial<Sample> => ({
  looking: { sideways: SCREEN.sideways + sideways, down: SCREEN.down + down },
})

/** Acts out scenes one after another, and answers what was noted: kind, start, seconds. */
function act(...scenes: Scene[]) {
  const finder = new MomentFinder()
  const found: Moment[] = []
  let time = 0
  for (const [seconds, what, every = 300] of scenes) {
    const end = time + seconds * 1000
    for (; time < end; time += every) {
      const wobble = 3 * Math.sin(time / 700) // nobody sits still either
      const { looking = SCREEN, ...rest } = what ?? {}
      const direction = looking && { ...looking, sideways: looking.sideways + wobble }
      found.push(...finder.add({ time, onPage: true, faces: 1, looking: direction, ...rest }))
    }
  }
  found.push(...finder.finish())
  return found.map(({ kind, start, end }) => [
    kind,
    Math.round(start / 1000),
    Math.round((end - start) / 1000),
  ])
}

const NO_FACE = { faces: 0, looking: null }

test('one long look away is noted, with its start and length', () => {
  expect(act([20], [8, at(40)], [10])).toEqual([['looked_away', 20, 8]])
  expect(act([20], [8, at(0, 35)], [10])).toEqual([['looked_away', 20, 8]])
})

test('looking at the same place again and again is noted', () => {
  const glance: Scene[] = [
    [5, undefined],
    [2, at(-40, 10)],
  ]
  expect(act([20], ...glance, ...glance, ...glance, ...glance, [10])).toEqual([
    ['same_place', 25, 23],
  ])
})

test('thinking is not noted: short looks in all directions', () => {
  const places = [at(35), at(-30, 10), at(0, -40), at(10, 30), at(-40), at(30, 25), at(20, -35)]
  expect(act([20], ...places.flatMap((place): Scene[] => [[3, place], [4]]))).toEqual([])
})

test('reading a wide screen is not noted', () => {
  expect(act([10], [8, at(20)], [8, at(-20)], [8, at(0, 15)], [10])).toEqual([])
  // Starting on one side doesn't make the other side "away".
  expect(act([20, at(20)], [10, at(-24)])).toEqual([])
})

test('someone who always looks at a second screen is judged by their own normal', () => {
  expect(act([60, at(45)])).toEqual([])
})

test('nothing is judged before the normal direction is known', () => {
  expect(act([3, at(40)], [30])).toEqual([])
})

test('a missing face and another face are noted, a bad picture is not', () => {
  expect(act([20], [6, NO_FACE], [20])).toEqual([['no_face', 20, 6]])
  expect(act([20], [4, { faces: 2 }], [20])).toEqual([['another_face', 20, 4]])
  expect(act([20], [0.6, NO_FACE], [5], [0.6, { faces: 2 }], [5])).toEqual([])
})

test('a bad picture does not cut a moment in two', () => {
  expect(act([20], [4, at(40)], [0.3, NO_FACE], [4, at(40)], [10])).toEqual([
    ['looked_away', 20, 8],
  ])
})

test('another tab is noted, although browsers look only once a second then', () => {
  expect(act([20], [10, { onPage: false }, 1000], [10])).toEqual([['left_page', 20, 9]])
  expect(act([20], [1, { onPage: false }], [10])).toEqual([])
})

test('what is still going on when the call ends is noted', () => {
  expect(act([20], [7, at(40)])).toEqual([['looked_away', 20, 7]])
})

test('the website can only talk to our server and LiveKit, so no usage data reaches Google', () => {
  expect(page).toMatch(
    /Content-Security-Policy"\s+content="connect-src 'self' https:\/\/\*\.livekit\.cloud wss:\/\/\*\.livekit\.cloud"/,
  )
})
