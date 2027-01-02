import { useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import {
  Link,
  redirect,
  useActionData,
  useLoaderData,
  useNavigation,
  useSubmit,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Job } from '../api'
import LengthPicker from '../LengthPicker'
import Field from './Field'
import { IMPORTANCE, LEVELS, PRACTICAL } from './options'
import PageHead from './PageHead'
import { attempt, load, useCanEdit } from './session'

const MAX_ITEMS = 10
const MAX_OWN = 3
const LENGTHS = [5, 10, 15, 20, 30, 45, 60]
const USUAL_QUESTIONS = ['next_job', 'expected_salary', 'notice_period', 'location']

/** One form for both a new job (no jobId in the address) and changing an existing one. */
export function loader({ params, request }: LoaderFunctionArgs) {
  return params.jobId ? load<Job>(`/jobs/${params.jobId}`, request) : null
}

export async function action({ params, request }: ActionFunctionArgs) {
  const body = await request.json()
  return attempt(async () => {
    const job = params.jobId
      ? await api<Job>(`/jobs/${params.jobId}`, 'PUT', body)
      : await api<Job>('/jobs', 'POST', body)
    return redirect(`/jobs/${job.id}`)
  })
}

export function Component() {
  const job = useLoaderData<Job | null>()
  const result = useActionData() as { error: string } | undefined
  const submit = useSubmit()
  const busy = useNavigation().state !== 'idle'
  const canEdit = useCanEdit()
  const nextKey = useRef(1000)
  const [items, setItems] = useState(() =>
    (job?.looking_for ?? [{ text: '', importance: 'must' }]).map((item, key) => ({ key, ...item })),
  )
  const [own, setOwn] = useState(() =>
    (job?.practical_own ?? []).map((text, key) => ({ key, text })),
  )
  const length = job?.interview_minutes ?? 20
  const lengths = [...new Set([...LENGTHS, length])].sort((a, b) => a - b)
  const title = job ? 'Edit job' : 'Post a job'

  if (!canEdit) return <p>Viewers can't change jobs. Ask an owner of your team for access.</p>

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const importance = form.getAll('importance') as string[]
    submit(
      {
        title: String(form.get('title')),
        level: String(form.get('level')),
        interview_minutes: Number(form.get('interview_minutes')),
        description: String(form.get('description')),
        looking_for: form
          .getAll('text')
          .map((text, index) => ({ text: String(text), importance: importance[index] })),
        practical: form.getAll('practical').map(String),
        practical_own: form.getAll('practical_own').map(String),
        team_values: String(form.get('team_values')),
        tell_candidates: String(form.get('tell_candidates')),
      },
      { method: 'post', encType: 'application/json' },
    )
  }

  return (
    <>
      <title>{`${title} | RecruitVox`}</title>
      <PageHead
        title={title}
        trail={
          job
            ? [
                ['Jobs', '/jobs'],
                [job.title, `/jobs/${job.id}`],
              ]
            : [['Jobs', '/jobs']]
        }
      />
      <form className="form sections" onSubmit={save}>
        <Group title="The role">
          <Field label="Job title" name="title" defaultValue={job?.title} maxLength={120} />
          <div className="field short">
            <label htmlFor="level">Level</label>
            <select id="level" name="level" defaultValue={job?.level ?? 'mid'}>
              <Options of={LEVELS} />
            </select>
          </div>
          <div className="field">
            <label htmlFor="description">Job description</label>
            <textarea
              id="description"
              name="description"
              rows={8}
              maxLength={10_000}
              defaultValue={job?.description}
              required
            />
          </div>
        </Group>
        <Group title="What you are looking for" hint="The report gives each of these a score.">
          <ul className="items">
            {items.map((item, index) => (
              <li key={item.key}>
                <input
                  name="text"
                  aria-label={`Quality or skill ${index + 1}`}
                  placeholder={index === 0 ? 'Makes slow database queries fast' : undefined}
                  defaultValue={item.text}
                  maxLength={200}
                  required
                />
                <select
                  name="importance"
                  aria-label={`Importance ${index + 1}`}
                  defaultValue={item.importance}
                >
                  <Options of={IMPORTANCE} />
                </select>
                {items.length > 1 ? (
                  <button
                    type="button"
                    className="link"
                    aria-label={`Remove quality or skill ${index + 1}`}
                    onClick={() => setItems(items.filter(({ key }) => key !== item.key))}
                  >
                    Remove
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
          {items.length < MAX_ITEMS ? (
            <button
              type="button"
              className="link"
              onClick={() =>
                setItems([...items, { key: nextKey.current++, text: '', importance: 'important' }])
              }
            >
              Add another
            </button>
          ) : null}
        </Group>
        <Group title="The interview">
          <LengthPicker
            legend="Length in minutes"
            name="interview_minutes"
            lengths={lengths}
            defaultValue={length}
          />
          <fieldset className="checks">
            <legend>Practical questions</legend>
            <p className="muted">Asked near the end. The answers never change the score.</p>
            {Object.entries(PRACTICAL).map(([key, label]) => (
              <label key={key}>
                <input
                  type="checkbox"
                  name="practical"
                  value={key}
                  defaultChecked={(job?.practical ?? USUAL_QUESTIONS).includes(key)}
                />
                <span>
                  {label}
                  {key === 'current_salary' ? (
                    <span className="muted"> (the EU and some US states don't allow this)</span>
                  ) : null}
                </span>
              </label>
            ))}
            {own.length ? (
              <ul className="items own">
                {own.map(({ key, text }, index) => (
                  <li key={key}>
                    <input
                      name="practical_own"
                      aria-label={`Your own practical question ${index + 1}`}
                      placeholder={index === 0 ? 'Do you have a driving licence?' : undefined}
                      defaultValue={text}
                      maxLength={200}
                      required
                    />
                    <button
                      type="button"
                      className="link"
                      aria-label={`Remove your own practical question ${index + 1}`}
                      onClick={() => setOwn(own.filter((item) => item.key !== key))}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            ) : null}
            {own.length < MAX_OWN ? (
              <button
                type="button"
                className="link"
                onClick={() => setOwn([...own, { key: nextKey.current++, text: '' }])}
              >
                Add your own practical question
              </button>
            ) : null}
          </fieldset>
        </Group>
        <Group title="For the interviewer">
          <LongField
            label="How your team works (optional)"
            name="team_values"
            defaultValue={job?.team_values}
            hint="The report scores how well a candidate fits this. Candidates don't see it."
          />
          <LongField
            label="What you tell candidates (optional)"
            name="tell_candidates"
            defaultValue={job?.tell_candidates}
            hint="Such as the pay range, benefits and next steps. Candidates can read it, and the interviewer answers their questions from it."
          />
        </Group>
        <div className="finish">
          {job?.approved ? (
            <p>If you change the job, its interview plan needs to be approved again.</p>
          ) : null}
          {result ? <p role="alert">{result.error}</p> : null}
          <div className="actions">
            <button className="button" disabled={busy}>
              {job ? 'Save changes' : 'Post job'}
            </button>
            <Link className="button quiet" to={job ? `/jobs/${job.id}` : '/jobs'}>
              Cancel
            </Link>
          </div>
        </div>
      </form>
    </>
  )
}

type GroupProps = { title: string; hint?: string; children: ReactNode }

function Group({ title, hint, children }: GroupProps) {
  const id = useId()
  return (
    <section role="group" aria-labelledby={id}>
      <div>
        <h2 id={id}>{title}</h2>
        {hint ? <p className="muted">{hint}</p> : null}
      </div>
      <div className="form">{children}</div>
    </section>
  )
}

type LongFieldProps = { label: string; name: string; defaultValue?: string; hint: string }

function LongField({ label, name, defaultValue, hint }: LongFieldProps) {
  return (
    <div className="field">
      <label htmlFor={name}>{label}</label>
      <textarea
        id={name}
        name={name}
        rows={3}
        maxLength={3000}
        defaultValue={defaultValue}
        aria-describedby={`${name}-hint`}
      />
      <p id={`${name}-hint`} className="muted">
        {hint}
      </p>
    </div>
  )
}

function Options({ of }: { of: Record<string, string> }) {
  return Object.entries(of).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ))
}
