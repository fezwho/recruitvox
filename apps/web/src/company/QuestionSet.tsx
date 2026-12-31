import { useRef, useState, type FormEvent } from 'react'
import { useBlocker, useFetcher } from 'react-router'
import { api, type Question } from '../api'
import type { QuestionChange, QuestionResult } from './changeQuestions'
import { attempt, useCanEdit } from './session'

const MAX_QUESTIONS = 15

type Props = {
  /** Of the job or the candidate in our API. */
  path: string
  questions: Question[]
  approved: boolean
  draftFrom: string
}

/** Draft, edit and approve the questions of a job or of one candidate. */
export default function QuestionSet({ path, questions, approved, draftFrom }: Props) {
  const fetcher = useFetcher<QuestionResult>()
  const canEdit = useCanEdit()
  const [writing, setWriting] = useState(false)
  const [replacing, setReplacing] = useState(false)
  // Points at the questions being changed. Saving loads new ones, which ends the editing.
  const [changing, setChanging] = useState<Question[]>()

  const busy = fetcher.state !== 'idle'
  const change = (body: QuestionChange) =>
    fetcher.submit(body, { method: 'post', encType: 'application/json' })
  const drafting = busy && (fetcher.json as QuestionChange | undefined)?.intent === 'draft'
  const error = fetcher.data?.error ? <p role="alert">{fetcher.data.error}</p> : null

  function draft() {
    setReplacing(false)
    change({ intent: 'draft' })
  }

  if (drafting) {
    return <p role="status">Reading {draftFrom} and writing questions. This takes a few seconds.</p>
  }
  if (questions.length === 0 && !(canEdit && writing)) {
    if (!canEdit) return <p>No questions yet. A recruiter or owner in your team can add them.</p>
    return (
      <>
        <p>No questions yet. Let AI draft them from {draftFrom}, or write your own.</p>
        {error}
        <div className="actions">
          <button className="button" onClick={draft}>
            Draft questions
          </button>
          <button className="button quiet" onClick={() => setWriting(true)}>
            Write my own
          </button>
        </div>
      </>
    )
  }
  if (!canEdit || (approved && changing !== questions)) {
    return (
      <>
        <p>{approved ? 'Approved.' : 'Waiting for approval by a recruiter or owner.'}</p>
        <ol className="questions">
          {questions.map(({ text, good_answer }, index) => (
            <li key={index}>
              <p className="asked">{text}</p>
              {good_answer ? <p className="muted">A good answer: {good_answer}</p> : null}
            </li>
          ))}
        </ol>
        {canEdit ? (
          <div className="actions">
            <button className="button quiet" onClick={() => setChanging(questions)}>
              Change questions
            </button>
          </div>
        ) : null}
      </>
    )
  }
  return (
    <>
      {questions.length > 0 ? (
        <p>
          {approved
            ? 'These are approved. Your changes count once you approve them.'
            : 'Check each question and change what you like. Nothing is asked until you approve.'}
        </p>
      ) : null}
      <Editor
        key={JSON.stringify(questions)}
        path={path}
        questions={questions}
        busy={busy}
        saved={fetcher.data?.saved === true}
        onSave={(edited, approve) =>
          change({ intent: 'save', questions: edited, approved: approve })
        }
      >
        {error}
      </Editor>
      {questions.length > 0 ? (
        replacing ? (
          <div className="actions">
            <p>Replace all of these with a new draft?</p>
            <button className="button" onClick={draft}>
              Replace
            </button>
            <button className="button quiet" onClick={() => setReplacing(false)}>
              Keep them
            </button>
          </div>
        ) : (
          <button className="link" onClick={() => setReplacing(true)}>
            Start over with a new draft
          </button>
        )
      ) : null}
    </>
  )
}

type EditorProps = {
  path: string
  questions: Question[]
  busy: boolean
  saved: boolean
  onSave: (questions: Question[], approved: boolean) => void
  children: React.ReactNode
}

function Editor({ path, questions, busy, saved, onSave, children }: EditorProps) {
  const nextKey = useRef(1000)
  const [items, setItems] = useState(() =>
    (questions.length ? questions : [{ text: '', good_answer: '' }]).map((question, key) => ({
      key,
      ...question,
    })),
  )
  const [unsaved, setUnsaved] = useState(false)
  const [drafting, setDrafting] = useState<number>() // the key of the question
  const [draftError, setDraftError] = useState<string>()
  useBlocker(
    ({ currentLocation, nextLocation }) =>
      unsaved &&
      currentLocation.pathname !== nextLocation.pathname &&
      !window.confirm('Leave without saving your changes to the questions?'),
  )

  function changeItems(changed: typeof items) {
    setItems(changed)
    setUnsaved(true)
  }

  const write = (key: number, change: Partial<Question>) =>
    setItems((now) => now.map((item) => (item.key === key ? { ...item, ...change } : item)))

  /** Fills an empty question. Straight to the API, because nothing is saved or loaded again. */
  async function draftOne(key: number) {
    setDrafting(key)
    setDraftError(undefined)
    const written = items.map(({ text }) => text.trim()).filter(Boolean)
    const result = await attempt<Question | { error: string }>(() =>
      api<Question>(`${path}/questions/draft-one`, 'POST', { written }),
    )
    setDrafting(undefined)
    if ('error' in result) return setDraftError(result.error)
    write(key, result)
    setUnsaved(true)
  }

  function moveUp(index: number) {
    changeItems(items.with(index - 1, items[index]).with(index, items[index - 1]))
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const button = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null
    setUnsaved(false)
    onSave(
      items.map(({ text, good_answer }) => ({ text, good_answer })),
      button?.value === 'approve',
    )
  }

  return (
    <form className="form" onSubmit={save} onInput={() => setUnsaved(true)}>
      <ol className="questions">
        {items.map((item, index) => (
          <li key={item.key}>
            <div className="field">
              <label htmlFor={`text-${item.key}`}>Question {index + 1}</label>
              <textarea
                id={`text-${item.key}`}
                rows={2}
                maxLength={500}
                value={item.text}
                onChange={(event) => write(item.key, { text: event.target.value })}
                readOnly={drafting === item.key}
                required
              />
            </div>
            <div className="field">
              <label htmlFor={`answer-${item.key}`}>
                What a good answer shows
                <span className="visually-hidden"> for question {index + 1}</span>
              </label>
              <textarea
                id={`answer-${item.key}`}
                rows={2}
                maxLength={1000}
                value={item.good_answer}
                onChange={(event) => write(item.key, { good_answer: event.target.value })}
                readOnly={drafting === item.key}
              />
            </div>
            <div className="actions">
              {drafting === item.key ? (
                <span role="status">Writing a question. This takes a few seconds.</span>
              ) : item.text.trim() || item.good_answer.trim() ? null : (
                <button
                  type="button"
                  className="link"
                  aria-label={`Draft question ${index + 1} with AI`}
                  disabled={drafting !== undefined}
                  onClick={() => draftOne(item.key)}
                >
                  Draft with AI
                </button>
              )}
              {index > 0 ? (
                <button
                  type="button"
                  className="link"
                  aria-label={`Move up question ${index + 1}`}
                  onClick={() => moveUp(index)}
                >
                  Move up
                </button>
              ) : null}
              {items.length > 1 ? (
                <button
                  type="button"
                  className="link"
                  aria-label={`Remove question ${index + 1}`}
                  onClick={() => changeItems(items.filter(({ key }) => key !== item.key))}
                >
                  Remove
                </button>
              ) : null}
            </div>
          </li>
        ))}
      </ol>
      {items.length < MAX_QUESTIONS ? (
        <button
          type="button"
          className="link"
          onClick={() =>
            changeItems([...items, { key: nextKey.current++, text: '', good_answer: '' }])
          }
        >
          Add a question
        </button>
      ) : null}
      {draftError ? <p role="alert">{draftError}</p> : null}
      {children}
      <div className="actions">
        <button className="button" value="approve" disabled={busy}>
          Approve questions
        </button>
        <button className="button quiet" value="save" disabled={busy}>
          Save without approving
        </button>
        <span role="status">{saved && !unsaved && !busy ? 'Saved' : null}</span>
      </div>
    </form>
  )
}
