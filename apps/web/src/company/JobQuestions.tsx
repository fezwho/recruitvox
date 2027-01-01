import { Link, useLoaderData, type ActionFunctionArgs, type LoaderFunctionArgs } from 'react-router'
import type { Job } from '../api'
import { changeQuestions } from './changeQuestions'
import { PRACTICAL } from './options'
import QuestionSet from './QuestionSet'
import { load } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Job>(`/jobs/${params.jobId}`, request)
}

export async function action({ params, request }: ActionFunctionArgs) {
  return changeQuestions(`/jobs/${params.jobId}/plan`, await request.json())
}

export function Component() {
  const job = useLoaderData<Job>()
  return (
    <>
      <title>{`Interview plan for ${job.title} | RecruitVox`}</title>
      <div className="title">
        <Link to={`/jobs/${job.id}`}>{job.title}</Link>
        <h1>Interview plan</h1>
      </div>
      <QuestionSet
        path={`/jobs/${job.id}/plan`}
        parts={job.parts}
        questions={job.questions}
        approved={job.approved}
        practical={[...job.practical.map((key) => PRACTICAL[key]), ...job.practical_own]}
      />
    </>
  )
}
