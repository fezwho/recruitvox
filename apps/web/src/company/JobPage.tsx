import {
  Link,
  redirect,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type CandidateSummary, type Job } from '../api'
import { Chevron } from '../icons'
import Schedule from '../timeline/Schedule'
import DeleteButton from './DeleteButton'
import { IMPORTANCE, INTERVIEW_STATES, LEVELS, PRACTICAL } from './options'
import PageHead from './PageHead'
import Score from './Score'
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

/** What to do next with the plan, and where it stands. */
function planStep({ questions, approved }: Job) {
  if (approved) return ['Approved', 'Open the plan']
  return questions.length
    ? ['Waiting for approval', 'Review the plan']
    : ['No questions yet', 'Write the plan']
}

function candidateStatus({ ready, approved, interview }: CandidateSummary) {
  if (interview?.report_state === 'writing') return 'Writing the report'
  if (interview?.report_state === 'ready') return 'Interviewed'
  if (interview) return INTERVIEW_STATES[interview.state]
  if (ready) return 'Ready to interview'
  return approved ? 'Waiting for the interview plan' : 'Questions need approval'
}

export function Component() {
  const { job, candidates } = useLoaderData<JobData>()
  const canEdit = useCanEdit()
  const [planStatus, planLink] = planStep(job)

  return (
    <>
      <title>{`${job.title} | RecruitVox`}</title>
      <PageHead
        title={job.title}
        trail={[['Jobs', '/jobs']]}
        note={`${LEVELS[job.level]}, ${job.interview_minutes} minute interview`}
      >
        {canEdit ? (
          <>
            <Link className="button quiet" to="edit">
              Edit job
            </Link>
            <Link className="button" to="candidates/new">
              Add a candidate
            </Link>
          </>
        ) : null}
      </PageHead>
      <div className="with-side">
        <div className="main">
          <section>
            <h2>Candidates</h2>
            {candidates.length === 0 ? (
              <p className="empty">No candidates yet.</p>
            ) : (
              <Candidates candidates={candidates} />
            )}
          </section>
          <About job={job} />
          <DeleteButton
            label="Delete job"
            question={
              candidates.length
                ? 'Delete this job, its candidates and their CVs for everyone in your team?'
                : 'Delete this job for everyone in your team?'
            }
          />
        </div>
        <section className="side">
          <div className="heading">
            <h2>Interview plan</h2>
            <span className="muted">{planStatus}</span>
          </div>
          <Schedule parts={job.parts} />
          <Link className="button quiet" to="questions">
            {planLink}
          </Link>
        </section>
      </div>
    </>
  )
}

function Candidates({ candidates }: { candidates: CandidateSummary[] }) {
  return (
    <table className="table">
      <thead>
        <tr>
          <th scope="col">Name</th>
          <th scope="col">Status</th>
          <th scope="col">Score</th>
          <td className="go" />
        </tr>
      </thead>
      <tbody>
        {candidates.map((candidate) => (
          <tr key={candidate.id}>
            <th scope="row">
              <Link to={`candidates/${candidate.id}`}>{candidate.name}</Link>
              <span className="muted">{candidate.email}</span>
            </th>
            <td>{candidateStatus(candidate)}</td>
            <td className="score">
              {candidate.interview?.report_state === 'ready' ? (
                <Score score={candidate.interview.score} />
              ) : null}
            </td>
            <td className="go">
              <Chevron />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function About({ job }: { job: Job }) {
  const practical = [...job.practical.map((key) => PRACTICAL[key]), ...job.practical_own]
  return (
    <section>
      <h2>About the job</h2>
      <dl className="details">
        <div>
          <dt>Looking for</dt>
          <dd>
            <ul className="wanted">
              {job.looking_for.map(({ text, importance }, index) => (
                <li key={index}>
                  {text} <span className="muted">{IMPORTANCE[importance]}</span>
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
  )
}
