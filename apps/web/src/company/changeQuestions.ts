import { data } from 'react-router'
import { api, type Part, type Question } from '../api'
import { attempt } from './session'

export type QuestionResult = { error?: string; saved?: boolean } | undefined
export type QuestionChange =
  | { intent: 'draft' }
  /** Only the plan of a job has parts to save. */
  | { intent: 'save'; parts?: Part[]; questions: Question[]; approved: boolean }

/** The action behind QuestionSet. `path` is the plan of a job or the questions of a candidate. */
export async function changeQuestions(path: string, change: QuestionChange) {
  const result = await attempt<QuestionResult>(async () => {
    if (change.intent === 'draft') {
      await api(`${path}/draft`, 'POST')
      return {}
    }
    const { parts, questions, approved } = change
    await api(path, 'PUT', { parts, questions, approved })
    return { saved: true }
  })
  // An error status stops the router from loading the page again, which keeps what was typed.
  return result?.error ? data(result, { status: 400 }) : result
}
