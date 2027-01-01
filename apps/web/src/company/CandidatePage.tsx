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
import QuestionSet from './QuestionSet'
import { attempt, load } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Candidate>(`/candidates/${params.candidateId}`, request)
}

export async function action({ params, request }: ActionFunctionArgs) {
  const path = `/candidates/${params.candidateId}`
  if (request.headers.get('content-type')?.includes('json')) {
    const change = await request.json()
    return change.intent === 'link' ? createLink(path, change.days) : changeQuestions(path, change)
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
          path={`/candidates/${candidate.id}`}
          questions={candidate.questions}
          approved={candidate.approved}
          draftFrom="the CV"
        />
      </section>
      {['live', 'finished'].includes(candidate.interview?.state ?? '') ? null : (
        <AskOrder candidate={candidate} />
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
function AskOrder({ candidate: { job, plan } }: { candidate: Candidate }) {
  const { minutes, questions, fits } = plan
  if (!questions.length) return null
  return (
    <section>
      <h2>Order of all questions</h2>
      <p>
        {minutes < job.interview_minutes
          ? `This job asks for ${job.interview_minutes} minutes, but interviews are limited to ${minutes} for now. `
          : `The interview lasts ${minutes} minutes. `}
        {fits < questions.length
          ? `That is enough for about ${fits === 1 ? '1 question' : `${fits} questions`}. The grey ones may not be asked.`
          : 'That is enough for all of these.'}
      </p>
      <ol className="order">
        {questions.map(({ text }, index) => (
          <li key={index} className={index < fits ? undefined : 'muted'}>
            {text}
          </li>
        ))}
      </ol>
    </section>
  )
}
