import {
  Link,
  redirect,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type CandidateSummary, type Job } from '../api'
import DeleteButton from './DeleteButton'
import { IMPORTANCE, INTERVIEW_STATES, LEVELS, outOfFive, PRACTICAL } from './options'
import { attempt, load, useCanEdit } from './session'

type JobData = { job: Job; candidates: CandidateSummary[] }

export async function loader({ params, request }: LoaderFunctionArgs): Promise<JobData> {
  const [job, candidates] = await Promise.all([
    load<Job>(`/jobs/${params.jobId}`, request),
    load<CandidateSummary[]>(`/jobs/${params.jobId}/candidates`, request),
  ])
  return { job, candidates }
}

/** The only change on this page is deleting the job. */
export function action({ params }: ActionFunctionArgs) {
  return attempt(async () => {
    await api(`/jobs/${params.jobId}`, 'DELETE')
    return redirect('/jobs')
  })
}

function planStatus({ questions, approved }: Job) {
  if (approved) return 'Approved'
  return questions.length ? 'Waiting for approval' : 'No questions yet'
}

function candidateStatus({ ready, approved, interview }: CandidateSummary) {
  if (interview?.report_state === 'writing') return 'Writing the report'
  if (interview?.report_state === 'ready') {
    return interview.score === null ? 'No score' : outOfFive(interview.score)
  }
  if (interview) return INTERVIEW_STATES[interview.state]
  if (ready) return 'Ready to interview'
  return approved ? 'Waiting for the interview plan' : 'Questions need approval'
}

export function Component() {
  const { job, candidates } = useLoaderData<JobData>()
  const canEdit = useCanEdit()
  const practical = [...job.practical.map((key) => PRACTICAL[key]), ...job.practical_own]

  return (
    <>
      <title>{`${job.title} | RecruitVox`}</title>
      <h1>{job.title}</h1>
      <ul className="rows">
        <li className="job-row">
          <Link to="questions">Interview plan</Link>
          <span>{planStatus(job)}</span>
        </li>
      </ul>
      <section>
        <div className="heading">
          <h2>Candidates</h2>
          {canEdit ? (
            <Link className="button" to="candidates/new">
              Add a candidate
            </Link>
          ) : null}
        </div>
        {candidates.length === 0 ? (
          <p>No candidates yet.</p>
        ) : (
          <ul className="rows">
            {candidates.map((candidate) => (
              <li key={candidate.id} className="job-row">
                <Link to={`candidates/${candidate.id}`}>{candidate.name}</Link>
                <span>{candidateStatus(candidate)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section>
        <div className="heading">
          <h2>About the job</h2>
          {canEdit ? (
            <Link className="button quiet" to="edit">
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
          {practical.length ? (
            <div>
              <dt>Practical questions</dt>
              <dd>{practical.join(', ')}</dd>
            </div>
          ) : null}
          {job.team_values ? (
            <div>
              <dt>How your team works</dt>
              <dd className="description">{job.team_values}</dd>
            </div>
          ) : null}
          {job.tell_candidates ? (
            <div>
              <dt>Told to candidates</dt>
              <dd className="description">{job.tell_candidates}</dd>
            </div>
          ) : null}
          <div>
            <dt>Description</dt>
            <dd className="description">{job.description}</dd>
          </div>
        </dl>
      </section>
      <DeleteButton
        label="Delete job"
        question={
          candidates.length
            ? 'Delete this job, its candidates and their CVs for everyone in your team?'
            : 'Delete this job for everyone in your team?'
        }
      />
    </>
  )
}
