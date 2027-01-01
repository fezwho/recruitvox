import type { Part, Question } from '../api'

/** Questions whose topic was removed go to the first topic, as in the interview. */
export function byPart<Q extends Question>(parts: Part[], questions: Q[]) {
  const known = new Set(parts.map(({ id }) => id))
  const home = parts.find(({ kind }) => kind === 'topic')?.id
  const partOf = (question: Q) => (known.has(question.part) ? question.part : home)
  return parts.map((part) => ({
    part,
    questions: questions.filter((question) => partOf(question) === part.id),
  }))
}

/** One group per part, in order. Interviews from before the plan end up in a single one. */
export function inParts<Item extends { part?: string | null }>(items: Item[]) {
  const groups: { part: string; items: Item[] }[] = []
  for (const item of items) {
    const part = item.part ?? ''
    const last = groups.at(-1)
    if (last?.part === part) last.items.push(item)
    else groups.push({ part, items: [item] })
  }
  return groups
}

export function minutes(count: number): string {
  return count === 1 ? '1 minute' : `${count} minutes`
}
