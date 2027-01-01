import { useRef, useState, type FormEvent } from 'react'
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
import Field from './Field'
import { IMPORTANCE, LEVELS } from './options'
import { attempt, load, useCanEdit } from './session'

const MAX_ITEMS = 10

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
      },
      { method: 'post', encType: 'application/json' },
    )
  }

  return (
    <>
      <title>{`${title} | RecruitVox`}</title>
      <h1>{title}</h1>
      <form className="form" onSubmit={save}>
        <Field label="Job title" name="title" defaultValue={job?.title} maxLength={120} />
        <div className="pair">
          <div className="field">
            <label htmlFor="level">Level</label>
            <select id="level" name="level" defaultValue={job?.level ?? 'mid'}>
              <Options of={LEVELS} />
            </select>
          </div>
          <Field
            label="Interview length in minutes"
            name="interview_minutes"
            type="number"
            min={4}
            max={60}
            defaultValue={job?.interview_minutes ?? 20}
          />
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
        <fieldset>
          <legend>What you are looking for</legend>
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
        </fieldset>
        {job?.approved ? (
          <p>If you change the job, its questions need to be approved again.</p>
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
      </form>
    </>
  )
}

function Options({ of }: { of: Record<string, string> }) {
  return Object.entries(of).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ))
}
