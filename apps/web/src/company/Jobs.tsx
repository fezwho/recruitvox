import { Link, useLoaderData, type LoaderFunctionArgs } from 'react-router'
import type { JobRow } from '../api'
import { Chevron } from '../icons'
import { LEVELS } from './options'
import PageHead from './PageHead'
import { load, useCanEdit } from './session'

export function loader({ request }: LoaderFunctionArgs) {
  return load<JobRow[]>('/jobs', request)
}

export function Component() {
  const jobs = useLoaderData<JobRow[]>()
  const canEdit = useCanEdit()
  return (
    <>
      <title>Jobs | RecruitVox</title>
      <PageHead title="Jobs">
        {canEdit ? (
          <Link className="button" to="/jobs/new">
            Post a job
          </Link>
        ) : null}
      </PageHead>
      {jobs.length === 0 ? (
        <p className="empty">
          {canEdit
            ? 'No jobs yet. Post one to describe the role and what you are looking for.'
            : 'No jobs yet. A recruiter or owner in your team can post one.'}
        </p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Job</th>
              <th scope="col">Interview plan</th>
              <th scope="col" className="number wide">
                Minutes
              </th>
              <th scope="col" className="number wide">
                Candidates
              </th>
              <th scope="col" className="number wide">
                Interviewed
              </th>
              <td className="go" />
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id}>
                <th scope="row">
                  <Link to={`/jobs/${job.id}`}>{job.title}</Link>
                  <span className="muted">{LEVELS[job.level]}</span>
                </th>
                <td>{job.approved ? 'Approved' : 'Needs approval'}</td>
                <td className="number wide">{job.interview_minutes}</td>
                <td className="number wide">{job.candidates}</td>
                <td className="number wide">{job.interviewed}</td>
                <td className="go">
                  <Chevron />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
