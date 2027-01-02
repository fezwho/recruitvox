import type { PartKind } from './api'
import type { Section, Spoken } from './timeline/times'

/** A made-up interview for the home page. */
const plan = (...minutes: number[]) =>
  (
    [
      ['Opening', 'opening'],
      ['Payments', 'topic'],
      ['Reliability', 'topic'],
      ['Practical questions', 'practical'],
      ["Candidate's questions", 'closing'],
    ] as [string, PartKind][]
  ).map(([title, kind], index) => ({ title, kind, minutes: minutes[index] }))

// What default_parts in apps/api/app/plan.py makes of each length.
export const PLANS = {
  10: plan(2, 3, 2, 2, 1),
  20: plan(5, 5, 5, 3, 2),
  30: plan(5, 10, 10, 3, 2),
  45: plan(5, 18, 17, 3, 2),
  60: plan(5, 25, 25, 3, 2),
}

// How many seconds each turn took. The interviewer and the candidate take turns.
const SECONDS = [
  ...[12, 40, 9, 54, 8, 47, 11, 58, 7, 24],
  ...[12, 66, 8, 39, 6, 31, 10, 54, 9, 43],
  ...[11, 57, 7, 28, 9, 62, 8, 44, 10, 51],
  ...[9, 18, 8, 26, 7, 15, 8, 21, 9, 33, 8, 14],
  ...[10, 12, 24, 9, 21, 7, 8],
]
const PAUSE = 2

export const TURNS: Spoken[] = SECONDS.map((seconds, index) => {
  const from = SECONDS.slice(0, index).reduce((sum, one) => sum + one + PAUSE, 0)
  return { speaker: index % 2 ? 'candidate' : 'interviewer', from, to: from + seconds }
})
export const LENGTH = TURNS.at(-1)!.to

export const SECTIONS: Section[] = [0, 10, 20, 30, 42].map((first, index, all) => ({
  title: PLANS[20][index].title,
  from: TURNS[first].from,
  to: TURNS[all[index + 1]]?.from ?? LENGTH,
}))

/** `turn` is the place of the answer in TURNS. The words in `proof` are why the score was given. */
export const CRITERIA = [
  {
    name: 'Finds the root cause',
    score: 5,
    turn: 11,
    question: 'Tell me about something you built that broke in production.',
    answer: 'Our payments service charged some customers twice. ',
    proof: 'I gave every payment a unique key, so a retry could never charge again.',
  },
  {
    name: 'Takes ownership',
    score: 4,
    turn: 15,
    question: 'Who worked on it?',
    answer: 'Two of us looked into it. ',
    proof: 'I owned the fix.',
  },
  {
    name: 'Checks the result',
    score: 4,
    turn: 21,
    question: 'How did you know it worked?',
    proof: 'We replayed a day of traffic and compared the totals.',
    rest: ' They matched.',
  },
  { name: 'Weighs alternatives', score: null },
]
