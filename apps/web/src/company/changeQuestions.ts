import { data } from 'react-router'
import { api, type Question } from '../api'
import { attempt } from './session'

export type QuestionResult = { error?: string; saved?: boolean } | undefined
export type QuestionChange =
  { intent: 'draft' } | { intent: 'save'; questions: Question[]; approved: boolean }

/** The action behind QuestionSet, for pages where `path` is the job or the candidate. */
export async function changeQuestions(path: string, change: QuestionChange) {
  const result = await attempt<QuestionResult>(async () => {
    if (change.intent === 'draft') {
      await api(`${path}/questions/draft`, 'POST')
      return {}
    }
    const { questions, approved } = change
    await api(`${path}/questions`, 'PUT', { questions, approved })
    return { saved: true }
  })
  // An error status stops the router from loading the page again, which keeps what was typed.
  return result?.error ? data(result, { status: 400 }) : result
}
