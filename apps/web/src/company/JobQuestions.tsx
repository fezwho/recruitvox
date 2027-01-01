import { Link, useLoaderData, type ActionFunctionArgs, type LoaderFunctionArgs } from 'react-router'
import type { Job } from '../api'
import { changeQuestions } from './changeQuestions'
import QuestionSet from './QuestionSet'
import { load } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Job>(`/jobs/${params.jobId}`, request)
}

export async function action({ params, request }: ActionFunctionArgs) {
  return changeQuestions(`/jobs/${params.jobId}`, await request.json())
}

export function Component() {
  const job = useLoaderData<Job>()
  return (
    <>
      <title>{`Questions for ${job.title} | RecruitVox`}</title>
      <div className="title">
        <Link to={`/jobs/${job.id}`}>{job.title}</Link>
        <h1>Questions for every candidate</h1>
      </div>
      <QuestionSet
        path={`/jobs/${job.id}`}
        questions={job.questions}
        approved={job.approved}
        draftFrom="the job"
      />
    </>
  )
}
