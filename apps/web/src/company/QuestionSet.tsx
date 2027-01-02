import { useState } from 'react'
import { useFetcher } from 'react-router'
import type { Part, Question } from '../api'
import Schedule from '../timeline/Schedule'
import type { QuestionChange, QuestionResult } from './changeQuestions'
import { byPart, minutes } from './parts'
import QuestionEditor from './QuestionEditor'
import { useCanEdit } from './session'

type Props = {
  /** Of the job or the candidate in our API. */
  path: string
  parts: Part[]
  questions: Question[]
  approved: boolean
  /** Only for a job, whose parts can be changed too: the practical questions it asks. */
  practical?: string[]
}

/** Draft, edit and approve the plan of a job, or the questions of one candidate. */
export default function QuestionSet({ path, parts, questions, approved, practical }: Props) {
  const fetcher = useFetcher<QuestionResult>()
  const canEdit = useCanEdit()
  const [writing, setWriting] = useState(false)
  const [replacing, setReplacing] = useState(false)
  // Points at the questions being changed. Saving loads new ones, which ends the editing.
  const [changing, setChanging] = useState<Question[]>()

  const isPlan = practical !== undefined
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
    return (
      <p role="status">
        Reading the {isPlan ? 'job and planning the interview' : 'CV and writing questions'}. This
        takes a few seconds.
      </p>
    )
  }
  if (questions.length === 0 && !(canEdit && writing)) {
    if (!canEdit) return <p>No questions yet. A recruiter or owner in your team can add them.</p>
    return (
      <div className="empty">
        <p>
          {isPlan
            ? 'No questions yet. Let AI draft topics and questions from the job, or write your own.'
            : 'No questions yet. Let AI draft them from the CV, or write your own.'}
        </p>
        {error}
        <div className="actions">
          <button className="button" onClick={draft}>
            Draft questions
          </button>
          <button className="button quiet" onClick={() => setWriting(true)}>
            Write my own
          </button>
        </div>
      </div>
    )
  }
  if (!canEdit || (approved && changing !== questions)) {
    return (
      <>
        <div className="heading">
          <p>{approved ? 'Approved.' : 'Waiting for approval by a recruiter or owner.'}</p>
          {canEdit ? (
            <button className="button quiet" onClick={() => setChanging(questions)}>
              {isPlan ? 'Change the plan' : 'Change questions'}
            </button>
          ) : null}
        </div>
        <div className={isPlan ? 'with-side' : undefined}>
          {isPlan ? (
            <div className="side">
              <Schedule parts={parts} />
            </div>
          ) : null}
          <div className="main">
            <Plan parts={parts} questions={questions} practical={practical} />
          </div>
        </div>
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
      <QuestionEditor
        key={JSON.stringify([parts, questions])}
        path={path}
        parts={parts}
        questions={questions}
        practical={practical}
        busy={busy}
        saved={fetcher.data?.saved === true}
        onSave={(edited) => change({ intent: 'save', ...edited })}
      >
        {error}
      </QuestionEditor>
      {questions.length > 0 ? (
        replacing ? (
          <div className="actions">
            <p>
              {isPlan
                ? 'Replace all topics and questions with a new draft?'
                : 'Replace all of these with a new draft?'}
            </p>
            <button className="button" onClick={draft}>
              Replace
            </button>
            <button className="button quiet" onClick={() => setReplacing(false)}>
              Keep them
            </button>
          </div>
        ) : (
          <p>
            <button className="link muted" onClick={() => setReplacing(true)}>
              Start over with a new draft
            </button>
          </p>
        )
      ) : null}
    </>
  )
}

/** To read, and not to change. */
function Plan({ parts, questions, practical }: Pick<Props, 'parts' | 'questions' | 'practical'>) {
  const isPlan = practical !== undefined
  const Title = isPlan ? 'h2' : 'h3'
  return byPart(parts, questions)
    .filter((group) => isPlan || group.questions.length)
    .map(({ part, questions }) => (
      <div key={part.id} className="part">
        <div className="heading">
          <Title>{part.title}</Title>
          {isPlan ? <span>{minutes(part.minutes)}</span> : null}
        </div>
        {part.kind === 'practical' ? <p>{practical?.join(', ')}</p> : null}
        {questions.length ? (
          <ol className="questions">
            {questions.map(({ text, good_answer }, index) => (
              <li key={index}>
                <p className="asked">{text}</p>
                {good_answer ? <p className="muted">A good answer: {good_answer}</p> : null}
              </li>
            ))}
          </ol>
        ) : null}
      </div>
    ))
}
