import {
  Link,
  redirect,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Candidate } from '../api'
import { changeQuestions } from './changeQuestions'
import { createLink } from './createLink'
import DeleteButton from './DeleteButton'
import InterviewStatus from './InterviewStatus'
import { minutes } from './parts'
import QuestionSet from './QuestionSet'
import { attempt, load } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Candidate>(`/candidates/${params.candidateId}`, request)
}

export async function action({ params, request }: ActionFunctionArgs) {
  const path = `/candidates/${params.candidateId}`
  if (request.headers.get('content-type')?.includes('json')) {
    const change = await request.json()
    return change.intent === 'link'
      ? createLink(path, change.days, change.extra_time)
      : changeQuestions(`${path}/questions`, change)
  }
  return attempt(async () => {
    await api(path, 'DELETE')
    return redirect(`/jobs/${params.jobId}`)
  })
}

export function Component() {
  const candidate = useLoaderData<Candidate>()
  const { job } = candidate
  return (
    <>
      <title>{`${candidate.name} | RecruitVox`}</title>
      <div className="heading">
        <div className="title">
          <Link to={`/jobs/${job.id}`}>{job.title}</Link>
          <h1>{candidate.name}</h1>
          <p className="muted">{candidate.email}</p>
        </div>
        <a className="button quiet" href={`/api/candidates/${candidate.id}/cv`}>
          Download CV
        </a>
      </div>
      <InterviewStatus candidate={candidate} />
      <section>
        <h2>Questions only for {candidate.name}</h2>
        <QuestionSet
          path={`/candidates/${candidate.id}/questions`}
          parts={job.parts}
          questions={candidate.questions}
          approved={candidate.approved}
        />
      </section>
      {['live', 'finished'].includes(candidate.interview?.state ?? '') ? null : (
        <WholeInterview candidate={candidate} />
      )}
      <details>
        <summary>What RecruitVox read in the CV</summary>
        <p className="description">{candidate.cv_text}</p>
      </details>
      <DeleteButton
        label="Delete candidate"
        question={`Delete ${candidate.name}, their CV and their interview?`}
      />
    </>
  )
}

/** Both sets of questions together, so nobody wonders later why one was never asked. */
function WholeInterview({ candidate: { job, plan } }: { candidate: Candidate }) {
  const planned = Math.ceil(plan.parts.reduce((sum, { seconds }) => sum + seconds, 0) / 60)
  const tooMany = plan.parts.some(({ questions, fits }) => fits < questions.length)
  return (
    <section>
      <h2>The whole interview</h2>
      <p>
        {planned < job.interview_minutes
          ? `This job asks for ${job.interview_minutes} minutes, but interviews are limited to ${planned} for now. `
          : `The interview lasts ${planned} minutes. `}
        {tooMany ? 'There may be no time for the grey questions.' : null}
      </p>
      {plan.parts.map(({ kind, title, seconds, questions, fits }) => (
        <div key={title} className="part">
          <div className="heading">
            <h3>{title}</h3>
            <span>{minutes(Math.max(1, Math.round(seconds / 60)))}</span>
          </div>
          {questions.length ? (
            <ol className="order">
              {questions.map(({ text }, index) => (
                <li key={index} className={index < fits ? undefined : 'muted'}>
                  {text}
                </li>
              ))}
            </ol>
          ) : kind === 'closing' ? null : (
            <p className="muted">No questions yet</p>
          )}
        </div>
      ))}
    </section>
  )
}
