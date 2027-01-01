import type { FormEvent } from 'react'
import { Link, useFetcher } from 'react-router'
import type { Candidate, InterviewSummary } from '../api'
import type { LinkResult } from './createLink'
import { day } from './options'
import SecretLink from './SecretLink'
import { useCanEdit } from './session'

/** Where this candidate's interview stands, and the one thing to do next. */
export default function InterviewStatus({ candidate }: { candidate: Candidate }) {
  const fetcher = useFetcher<LinkResult>()
  const canEdit = useCanEdit()
  const { name, job, interview, ready } = candidate
  const link = fetcher.data?.link
  const mayCreate = canEdit && ready && !['live', 'finished'].includes(interview?.state ?? '')

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    fetcher.submit(
      {
        intent: 'link',
        days: Number(form.get('days')),
        extra_time: Number(form.get('extra_time')),
      },
      { method: 'post', encType: 'application/json' },
    )
  }

  return (
    <div className="next">
      {interview ? (
        <p>{describe(interview, name)}</p>
      ) : ready ? (
        <p>{name} is ready for an interview.</p>
      ) : (
        <Missing candidate={candidate} />
      )}
      {interview?.state === 'finished' ? (
        <Link className="button" to="interview">
          Open the interview
        </Link>
      ) : null}
      {link ? (
        <SecretLink
          link={link}
          emailed={fetcher.data?.emailed}
          to={candidate.email}
          note="We can't show it again. Later changes to the job, CV or questions need a new link."
        />
      ) : mayCreate ? (
        <form onSubmit={create} className="new-link">
          <div className="field">
            <label htmlFor="days">Link works for</label>
            <select id="days" name="days" defaultValue="7">
              <option value="3">3 days</option>
              <option value="7">7 days</option>
              <option value="14">14 days</option>
              <option value="30">30 days</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="extra_time">Extra time, if {name} needs it</label>
            <select id="extra_time" name="extra_time" defaultValue="0">
              <option value="0">None</option>
              {[25, 50].map((percent) => (
                <option key={percent} value={percent}>
                  {percent}% more, {Math.ceil(job.interview_minutes * (1 + percent / 100))} minutes
                </option>
              ))}
            </select>
          </div>
          <button
            className={interview ? 'button quiet' : 'button'}
            disabled={fetcher.state !== 'idle'}
          >
            {interview ? 'Email a new link' : 'Email interview link'}
          </button>
        </form>
      ) : interview && !ready && interview.state !== 'finished' ? (
        <p>
          The link keeps the questions you approved earlier. To use your changes, approve{' '}
          {job.approved ? 'them' : 'everything'} and create a new link.
        </p>
      ) : null}
      {fetcher.data?.error ? <p role="alert">{fetcher.data.error}</p> : null}
    </div>
  )
}

function describe({ state, expires_at, finished_at }: InterviewSummary, name: string): string {
  switch (state) {
    case 'invited':
      return `Waiting for ${name}. The link works until ${day(expires_at)}.`
    case 'live':
      return `${name} is being interviewed right now.`
    case 'interrupted':
      return `${name}'s interview was cut off. The link still works until ${day(expires_at)}.`
    case 'expired':
      return `The link stopped working on ${day(expires_at)}, before an interview was finished.`
    case 'finished':
      return `${name} finished the interview on ${day(finished_at!)}.`
  }
}

function Missing({ candidate: { name, approved, job } }: { candidate: Candidate }) {
  return (
    <p>
      Before {name} can be interviewed, approve {approved ? null : 'the questions below'}
      {approved || job.approved ? null : ' and '}
      {job.approved ? null : <Link to={`/jobs/${job.id}/questions`}>the interview plan</Link>}.
    </p>
  )
}
