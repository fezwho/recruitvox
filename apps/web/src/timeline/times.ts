import type { Turn } from '../api'

/** Everything here is in seconds from the first word. */
export type Spoken = { speaker: Turn['speaker']; from: number; to: number }
export type Section = { title: string; from: number; to: number }

// About how long a word takes. Turns only say when they began.
const SECONDS_PER_WORD = 0.45

/** When each turn was spoken: until the next one begins, or for as long as its words take. */
export function spokenTimes(turns: Turn[], start: number): Spoken[] {
  const begins = turns.map(({ at }) => (Date.parse(at) - start) / 1000)
  return turns.map(({ speaker, text }, index) => {
    const from = begins[index]
    const words = from + 1 + text.split(/\s+/).length * SECONDS_PER_WORD
    return { speaker, from, to: Math.max(from + 1, Math.min(words, begins[index + 1] ?? words)) }
  })
}

/** Where each part of the plan began. Interviews from before the plan have none. */
export function sections(turns: Turn[], start: number, length: number): Section[] {
  const begins = turns.flatMap(({ part, at }, index) =>
    part && part !== turns[index - 1]?.part
      ? [{ title: part, from: (Date.parse(at) - start) / 1000 }]
      : [],
  )
  return begins.map((section, index) => ({ ...section, to: begins[index + 1]?.from ?? length }))
}

/** 95 is 1:35. */
export function clock(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds))
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}
