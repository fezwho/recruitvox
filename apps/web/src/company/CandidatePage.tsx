import {
  Link,
  redirect,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Candidate } from '../api'
import DeleteButton from './DeleteButton'
import { changeQuestions } from './changeQuestions'
import QuestionSet from './QuestionSet'
import { attempt, load } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Candidate>(`/candidates/${params.candidateId}`, request)
}

export async function action({ params, request }: ActionFunctionArgs) {
  const path = `/candidates/${params.candidateId}`
  if (request.headers.get('content-type')?.includes('json')) {
    return changeQuestions(path, await request.json())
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
      <title>{`${candidate.name} | Scanner`}</title>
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
      <p className="next">
        {candidate.ready ? (
          'Ready for an interview. Sending the link is being built.'
        ) : (
          <>
            Before {candidate.name} can be interviewed, approve{' '}
            {candidate.approved ? null : 'the questions below'}
            {candidate.approved || job.approved ? null : ' and '}
            {job.approved ? null : (
              <Link to={`/jobs/${job.id}/questions`}>the questions for every candidate</Link>
            )}
            .
          </>
        )}
      </p>
      <section>
        <h2>Questions only for {candidate.name}</h2>
        <QuestionSet
          questions={candidate.questions}
          approved={candidate.approved}
          draftFrom="the CV"
        />
      </section>
      <details>
        <summary>What Scanner read in the CV</summary>
        <p className="description">{candidate.cv_text}</p>
      </details>
      <DeleteButton label="Delete candidate" question={`Delete ${candidate.name} and their CV?`} />
    </>
  )
}
