import { useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useBlocker } from 'react-router'
import { api, type Part, type Question } from '../api'
import Schedule from '../timeline/Schedule'
import { byPart } from './parts'
import { attempt } from './session'

// The same limits as in our API.
const MAX_QUESTIONS = 30
const MAX_TOPICS = 6

type Item = Question & { key: number }
type Edited = { parts?: Part[]; questions: Question[]; approved: boolean }
type Props = {
  path: string
  parts: Part[]
  questions: Question[]
  /** Only for a job, whose parts can be changed too. */
  practical?: string[]
  busy: boolean
  saved: boolean
  onSave: (edited: Edited) => void
  children: ReactNode
}

export default function QuestionEditor(props: Props) {
  const { path, practical, busy, saved, onSave, children } = props
  const isPlan = practical !== undefined
  const Title = isPlan ? 'h2' : 'h3'
  const nextKey = useRef(1000)
  const [parts, setParts] = useState(props.parts)
  const [items, setItems] = useState<Item[]>(() =>
    props.questions.map((question, key) => ({ ...question, key })),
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

  // In the order they are asked. Each knows the part it is shown in.
  const ordered = byPart(parts, items).flatMap(({ part, questions }) =>
    questions.map((item) => ({ ...item, part: part.id })),
  )
  const askable = parts.filter(({ kind }) => kind === 'opening' || kind === 'topic')
  const topics = parts.filter(({ kind }) => kind === 'topic')
  const total = parts.reduce((sum, part) => sum + (part.minutes || 0), 0)

  function changeItems(changed: Item[]) {
    setItems(changed)
    setUnsaved(true)
  }

  function changeParts(changed: Part[]) {
    setParts(changed)
    setUnsaved(true)
  }

  const write = (key: number, change: Partial<Question>) =>
    setItems((now) => now.map((item) => (item.key === key ? { ...item, ...change } : item)))
  const rewrite = (id: string, change: Partial<Part>) =>
    changeParts(parts.map((part) => (part.id === id ? { ...part, ...change } : part)))

  /** One step up or down. At the edge of a part, it goes to the next one. */
  function move(item: Item, step: 1 | -1) {
    const index = ordered.findIndex(({ key }) => key === item.key)
    const neighbour = ordered[index + step]
    if (neighbour?.part === item.part) {
      changeItems(ordered.with(index + step, item).with(index, neighbour))
    } else {
      const part = askable[askable.findIndex(({ id }) => id === item.part) + step]
      changeItems(ordered.with(index, { ...item, part: part.id }))
    }
  }

  /** Whether there is a place to go in that direction. */
  function canMove(item: Item, step: 1 | -1) {
    const edge = askable.at(step === 1 ? -1 : 0)?.id
    const inEdge = ordered.filter(({ part }) => part === edge)
    return item.key !== inEdge.at(step === 1 ? -1 : 0)?.key
  }

  function moveTopicUp(topic: Part) {
    const index = parts.indexOf(topic)
    changeParts(parts.with(index - 1, topic).with(index, parts[index - 1]))
  }

  function removeTopic(topic: Part) {
    setItems(ordered.filter(({ part }) => part !== topic.id))
    changeParts(parts.filter((part) => part !== topic))
  }

  function addTopic() {
    const topic: Part = { id: crypto.randomUUID(), kind: 'topic', title: '', minutes: 5 }
    changeParts(parts.toSpliced(parts.indexOf(topics.at(-1)!) + 1, 0, topic))
  }

  /** Fills an empty question. Straight to the API, because nothing is saved or loaded again. */
  async function draftOne(key: number, { kind, title }: Part) {
    setDrafting(key)
    setDraftError(undefined)
    const written = ordered.map(({ text }) => text.trim()).filter(Boolean)
    const result = await attempt<Question | { error: string }>(() =>
      api<Question>(`${path}/draft-one`, 'POST', {
        kind,
        title: title.trim() || 'Skills for the job',
        written,
      }),
    )
    setDrafting(undefined)
    if ('error' in result) return setDraftError(result.error)
    write(key, { text: result.text, good_answer: result.good_answer })
    setUnsaved(true)
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const button = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null
    setUnsaved(false)
    onSave({
      parts: isPlan ? parts : undefined,
      questions: ordered.map(({ part, text, good_answer }) => ({ part, text, good_answer })),
      approved: button?.value === 'approve',
    })
  }

  return (
    <form
      className={isPlan ? 'with-side' : undefined}
      onSubmit={save}
      onInput={() => setUnsaved(true)}
    >
      {isPlan ? (
        <div className="side">
          <Schedule parts={parts} />
          <p>The interview lasts {total} minutes in total.</p>
        </div>
      ) : null}
      <div className="main">
        {parts.map((part) => {
          const topic = topics.indexOf(part) + 1
          const mine = ordered.filter((item) => item.part === part.id)
          if (!isPlan && !askable.includes(part)) return null
          return (
            <div key={part.id} className="part">
              {isPlan ? (
                <div className="part-head">
                  {topic ? (
                    <div className="field">
                      <label htmlFor={`title-${part.id}`}>Topic {topic}</label>
                      <input
                        id={`title-${part.id}`}
                        value={part.title}
                        onChange={(event) => rewrite(part.id, { title: event.target.value })}
                        maxLength={60}
                        required
                      />
                    </div>
                  ) : (
                    <Title>{part.title}</Title>
                  )}
                  <div className="field">
                    <label htmlFor={`minutes-${part.id}`}>
                      Minutes
                      <span className="visually-hidden"> for {part.title || `topic ${topic}`}</span>
                    </label>
                    <input
                      id={`minutes-${part.id}`}
                      type="number"
                      min={1}
                      max={60}
                      value={part.minutes || ''}
                      onChange={(event) =>
                        rewrite(part.id, { minutes: Number(event.target.value) })
                      }
                      required
                    />
                  </div>
                </div>
              ) : (
                <Title>{part.title}</Title>
              )}
              {part.kind === 'practical' ? (
                <>
                  <p>{practical?.join(', ')}</p>
                  <Link to="../edit" relative="path">
                    Change the practical questions
                  </Link>
                </>
              ) : null}
              {mine.length ? (
                <ol className="questions">
                  {mine.map((item) => {
                    const number = ordered.indexOf(item) + 1
                    return (
                      <li key={item.key}>
                        <div className="field">
                          <label htmlFor={`text-${item.key}`}>Question {number}</label>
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
                            <span className="visually-hidden"> for question {number}</span>
                          </label>
                          <textarea
                            id={`answer-${item.key}`}
                            rows={2}
                            maxLength={1000}
                            value={item.good_answer}
                            onChange={(event) =>
                              write(item.key, { good_answer: event.target.value })
                            }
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
                              aria-label={`Draft question ${number} with AI`}
                              disabled={drafting !== undefined}
                              onClick={() => draftOne(item.key, part)}
                            >
                              Draft with AI
                            </button>
                          )}
                          {canMove(item, -1) ? (
                            <button
                              type="button"
                              className="link"
                              aria-label={`Move up question ${number}`}
                              onClick={() => move(item, -1)}
                            >
                              Move up
                            </button>
                          ) : null}
                          {canMove(item, 1) ? (
                            <button
                              type="button"
                              className="link"
                              aria-label={`Move down question ${number}`}
                              onClick={() => move(item, 1)}
                            >
                              Move down
                            </button>
                          ) : null}
                          <button
                            type="button"
                            className="link"
                            aria-label={`Remove question ${number}`}
                            onClick={() =>
                              changeItems(ordered.filter(({ key }) => key !== item.key))
                            }
                          >
                            Remove
                          </button>
                        </div>
                      </li>
                    )
                  })}
                </ol>
              ) : null}
              {askable.includes(part) ? (
                <div className="actions">
                  {items.length < MAX_QUESTIONS ? (
                    <button
                      type="button"
                      className="link"
                      aria-label={`Add a question to ${part.title || `topic ${topic}`}`}
                      onClick={() =>
                        changeItems([
                          ...ordered,
                          { key: nextKey.current++, part: part.id, text: '', good_answer: '' },
                        ])
                      }
                    >
                      Add a question
                    </button>
                  ) : null}
                  {isPlan && topic > 1 ? (
                    <button
                      type="button"
                      className="link"
                      aria-label={`Move topic up, ${part.title}`}
                      onClick={() => moveTopicUp(part)}
                    >
                      Move topic up
                    </button>
                  ) : null}
                  {isPlan && topic && topics.length > 1 ? (
                    <button
                      type="button"
                      className="link"
                      aria-label={`Remove topic${mine.length ? ' and its questions' : ''}, ${part.title}`}
                      onClick={() => removeTopic(part)}
                    >
                      {mine.length ? 'Remove topic and its questions' : 'Remove topic'}
                    </button>
                  ) : null}
                </div>
              ) : null}
              {isPlan && part === topics.at(-1) && topics.length < MAX_TOPICS ? (
                <button type="button" className="link add-topic" onClick={addTopic}>
                  Add a topic
                </button>
              ) : null}
            </div>
          )
        })}
        {draftError ? <p role="alert">{draftError}</p> : null}
        {children}
        <div className="actions save-bar">
          <button className="button" value="approve" disabled={busy}>
            {isPlan ? 'Approve the plan' : 'Approve questions'}
          </button>
          <button className="button quiet" value="save" disabled={busy}>
            Save without approving
          </button>
          <span role="status">{saved && !unsaved && !busy ? 'Saved' : null}</span>
        </div>
      </div>
    </form>
  )
}
