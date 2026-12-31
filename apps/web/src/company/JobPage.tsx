import { useState } from 'react'
import {
  Form,
  Link,
  redirect,
  useActionData,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Job } from '../api'
import { IMPORTANCE, LEVELS } from './options'
import { attempt, load, useCanEdit } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Job>(`/jobs/${params.jobId}`, request)
}

/** The only change on this page is deleting the job. */
export function action({ params }: ActionFunctionArgs) {
  return attempt(async () => {
    await api(`/jobs/${params.jobId}`, 'DELETE')
    return redirect('/jobs')
  })
}

export function Component() {
  const job = useLoaderData<Job>()
  const result = useActionData() as { error: string } | undefined
  const canEdit = useCanEdit()
  const [confirming, setConfirming] = useState(false)

  return (
    <>
      <title>{`${job.title} | Scanner`}</title>
      <div className="heading">
        <h1>{job.title}</h1>
        {canEdit ? (
          <Link className="button" to="edit">
            Edit job
          </Link>
        ) : null}
      </div>
      <dl className="details">
        <div>
          <dt>Level</dt>
          <dd>{LEVELS[job.level]}</dd>
        </div>
        <div>
          <dt>Interview length</dt>
          <dd>{job.interview_minutes} minutes</dd>
        </div>
        <div>
          <dt>Looking for</dt>
          <dd>
            <ul className="rows">
              {job.looking_for.map(({ text, importance }, index) => (
                <li key={index}>
                  <span>{text}</span>
                  <span className="muted">{IMPORTANCE[importance]}</span>
                </li>
              ))}
            </ul>
          </dd>
        </div>
        <div>
          <dt>Description</dt>
          <dd className="description">{job.description}</dd>
        </div>
      </dl>
      <p className="muted">Adding CVs and sending interview links is being built.</p>
      {result ? <p role="alert">{result.error}</p> : null}
      {canEdit ? (
        confirming ? (
          <Form method="post" className="actions">
            <p>Delete this job for everyone in your team?</p>
            <button className="button">Delete job</button>
            <button type="button" className="button quiet" onClick={() => setConfirming(false)}>
              Keep it
            </button>
          </Form>
        ) : (
          <button className="link" onClick={() => setConfirming(true)}>
            Delete job
          </button>
        )
      ) : null}
    </>
  )
}
