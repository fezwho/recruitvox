import type { FormEvent } from 'react'
import { Link, useFetcher } from 'react-router'
import type { Candidate, InterviewSummary } from '../api'
import type { LinkResult } from './createLink'
import { day } from './options'
import SecretLink from './SecretLink'
import { useCanEdit, useMe } from './session'

/** Where this candidate's interview stands, and the one thing to do next. */
export default function InterviewStatus({ candidate }: { candidate: Candidate }) {
  const fetcher = useFetcher<LinkResult>()
  const canEdit = useCanEdit()
  const { name, job, interview, ready } = candidate
  const link = fetcher.data?.link
  const mayCreate = canEdit && ready && !['live', 'finished'].includes(interview?.state ?? '')

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const days = Number(new FormData(event.currentTarget).get('days'))
    fetcher.submit({ intent: 'link', days }, { method: 'post', encType: 'application/json' })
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
          label={`Send this link to ${name}. We can't show it again. Later changes to the job, CV or questions need a new link.`}
        >
          <EmailLink candidate={candidate} link={link} />
        </SecretLink>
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
          <button
            className={interview ? 'button quiet' : 'button'}
            disabled={fetcher.state !== 'idle'}
          >
            {interview ? 'Replace the link' : 'Create interview link'}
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
      {job.approved ? null : (
        <Link to={`/jobs/${job.id}/questions`}>the questions for every candidate</Link>
      )}
      .
    </p>
  )
}

/** Opens the sender's own email program, until Scanner can send emails itself. */
function EmailLink({ candidate, link }: { candidate: Candidate; link: string }) {
  const { company } = useMe()
  const subject = `Your interview for ${candidate.job.title} at ${company.name}`
  const body = `Hello ${candidate.name},

We'd like to invite you to a video interview for ${candidate.job.title}. You will talk with an AI interviewer, at any time that suits you. You need a computer with a camera and a microphone, and a quiet place.

This link is only for you:
${link}

${company.name}`
  return (
    <a
      className="button quiet"
      href={`mailto:${encodeURIComponent(candidate.email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`}
    >
      Write an email
    </a>
  )
}
