import { Link, useLoaderData, type LoaderFunctionArgs } from 'react-router'
import type { JobSummary } from '../api'
import { LEVELS } from './options'
import { load, useCanEdit } from './session'

export function loader({ request }: LoaderFunctionArgs) {
  return load<JobSummary[]>('/jobs', request)
}

export function Component() {
  const jobs = useLoaderData<JobSummary[]>()
  const canEdit = useCanEdit()
  return (
    <>
      <title>Jobs | RecruitVox</title>
      <div className="heading">
        <h1>Jobs</h1>
        {canEdit ? (
          <Link className="button" to="/jobs/new">
            Post a job
          </Link>
        ) : null}
      </div>
      {jobs.length === 0 ? (
        <p>
          {canEdit
            ? 'No jobs yet. Post one to describe the role and what you are looking for.'
            : 'No jobs yet. A recruiter or owner in your team can post one.'}
        </p>
      ) : (
        <ul className="rows">
          {jobs.map((job) => (
            <li key={job.id} className="job-row">
              <Link to={`/jobs/${job.id}`}>{job.title}</Link>
              <span>{LEVELS[job.level]}</span>
              <span>{job.interview_minutes} minutes</span>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
