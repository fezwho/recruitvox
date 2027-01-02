import { expect, test } from 'vitest'
import type { Turn } from '../api'
import { clock, sections, spokenTimes } from './times'

const START = Date.parse('2027-01-05T10:00:00Z')
const turn = (seconds: number, words: number, part?: string): Turn => ({
  speaker: 'candidate',
  text: Array(words).fill('word').join(' '),
  at: new Date(START + seconds * 1000).toISOString(),
  part,
})

test('a turn lasts as long as its words, but never into the next one', () => {
  const turns = [turn(0, 20), turn(60, 100), turn(70, 2), turn(70, 2)]
  expect(spokenTimes(turns, START).map(({ from, to }) => [from, to])).toEqual([
    [0, 10],
    [60, 70],
    [70, 71], // both at once still shows
    [70, 71.9],
  ])
})

test('each part lasts until the next one', () => {
  const turns = [turn(0, 1, 'Opening'), turn(5, 1, 'Opening'), turn(30, 1, 'Databases')]
  expect(sections(turns, START, 50)).toEqual([
    { title: 'Opening', from: 0, to: 30 },
    { title: 'Databases', from: 30, to: 50 },
  ])
  expect(sections([turn(0, 1)], START, 50)).toEqual([]) // from before interviews had a plan
})

test('times read like on a player', () => {
  expect([0, 9.6, 95, 3600, -2].map(clock)).toEqual(['0:00', '0:10', '1:35', '60:00', '0:00'])
})
