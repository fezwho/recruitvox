import { useRef, useState } from 'react'
import {
  redirect,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Candidate, type Interview, type Report, type Turn } from '../api'
import { clock, sections, spokenTimes } from '../timeline/times'
import Speech from '../timeline/Speech'
import DeleteButton from './DeleteButton'
import { day, MOMENTS } from './options'
import { inParts } from './parts'
import PageHead from './PageHead'
import { Overall, Scores } from './Report'
import { attempt, load } from './session'

type Data = { candidate: Candidate; interview: Interview }

export async function loader({ params, request }: LoaderFunctionArgs): Promise<Data> {
  const path = `/candidates/${params.candidateId}`
  const [candidate, interview] = await Promise.all([
    load<Candidate>(path, request),
    load<Interview>(`${path}/interview`, request),
  ])
  return { candidate, interview }
}

export async function action({ params, request }: ActionFunctionArgs) {
  const path = `/candidates/${params.candidateId}/interview`
  if ((await request.formData()).get('intent') === 'report') {
    return attempt(() => api(`${path}/report`, 'POST'))
  }
  return attempt(async () => {
    await api(path, 'DELETE')
    return redirect(`/jobs/${params.jobId}/candidates/${params.candidateId}`)
  })
}

export function Component() {
  const { candidate, interview } = useLoaderData<Data>()
  const videos = useRef(new Map<string, HTMLVideoElement>())
  const { recordings, transcript, moments, watched } = interview
  // When both speak at once, the turns arrive in the order they ended.
  const turns = (transcript ?? []).toSorted((a, b) => Date.parse(a.at) - Date.parse(b.at))
  // This one stays in view while you scroll. Otherwise a click further down plays out of sight.
  const [pinned, setPinned] = useState(recordings[0]?.id)
  const start = turns.length ? Date.parse(turns[0].at) : 0
  // Everything on the page is measured in seconds from the first word.
  const secondsAt = (at: string) => (Date.parse(at) - start) / 1000
  const spoken = spokenTimes(turns, start)
  const [now, setNow] = useState<number>() // nothing was played yet
  const saying =
    now === undefined ? -1 : spoken.findLastIndex(({ from }) => from <= Math.round(now))

  // Recordings that this browser can't play.
  const [failed, setFailed] = useState<string[]>([])
  const playable = recordings.some(({ id }) => !failed.includes(id))

  /** Jump to the moment, in the last recording that had started by then. */
  function seek(seconds: number) {
    const recording =
      recordings.findLast(({ started_at }) => secondsAt(started_at) <= seconds) ?? recordings[0]
    const video = videos.current.get(recording.id)
    if (!video) return
    setPinned(recording.id)
    setNow(seconds)
    video.currentTime = Math.max(0, seconds - secondsAt(recording.started_at))
    return video
  }

  const play = (at: string) =>
    seek(secondsAt(at))
      ?.play()
      .catch(() => {}) // the video shows what went wrong

  const source = (id: string) => `/api/candidates/${candidate.id}/interview/recordings/${id}`

  function pauseOthers(playing: HTMLVideoElement) {
    for (const video of videos.current.values()) if (video !== playing) video.pause()
  }

  function timeButton(at: string) {
    const time = clock(secondsAt(at))
    if (!playable) return <span className="muted">{time}</span>
    return (
      <button className="link" aria-label={`Play from ${time}`} onClick={() => play(at)}>
        {time}
      </button>
    )
  }

  return (
    <>
      <title>{`Interview with ${candidate.name} | RecruitVox`}</title>
      <PageHead
        title="Interview"
        trail={[
          ['Jobs', '/jobs'],
          [candidate.job.title, `/jobs/${candidate.job.id}`],
          [candidate.name, `/jobs/${candidate.job.id}/candidates/${candidate.id}`],
        ]}
        note={interview.finished_at ? `${candidate.name}, ${day(interview.finished_at)}` : null}
      />
      <div className="result">
        <div className="watch">
          {recordings.length ? (
            recordings.map(({ id, started_at }, index) =>
              failed.includes(id) ? (
                <p key={id} role="alert">
                  This browser can't play the recording. Open this page in Chrome or Edge, or{' '}
                  <a href={source(id)} download={`${candidate.name} interview`}>
                    download the recording
                  </a>
                  .
                </p>
              ) : (
                <video
                  key={id}
                  className={id === pinned ? 'pinned' : undefined}
                  ref={(video) => {
                    if (video) videos.current.set(id, video)
                    return () => void videos.current.delete(id)
                  }}
                  src={source(id)}
                  onError={() => setFailed((now) => [...now, id])}
                  aria-label={
                    recordings.length > 1
                      ? `Recording, part ${index + 1} of ${recordings.length}`
                      : 'Recording'
                  }
                  onLoadedMetadata={(event) => findLength(event.currentTarget)}
                  onPlay={(event) => {
                    setPinned(id)
                    pauseOthers(event.currentTarget)
                  }}
                  onTimeUpdate={({ currentTarget: video }) => {
                    if (!video.paused) setNow(secondsAt(started_at) + video.currentTime)
                  }}
                  preload="metadata"
                  controls
                  playsInline
                />
              ),
            )
          ) : (
            <p className="empty">There is no recording of this interview.</p>
          )}
          {turns.length ? (
            <Speech
              turns={spoken}
              sections={sections(turns, start, spoken.at(-1)!.to)}
              length={spoken.at(-1)!.to}
              picked={interview.report ? quotedTurns(interview.report, turns) : undefined}
              now={now}
              onSeek={playable ? seek : undefined}
            />
          ) : null}
          {recordings.length ? (
            <section>
              <h2>Moments to check</h2>
              {moments.length ? (
                <>
                  <ul className="turns">
                    {moments.map(({ kind, at, seconds }, index) => (
                      <li key={index}>
                        {timeButton(at)}
                        <span>
                          {MOMENTS[kind]} <span className="muted">for {length(seconds)}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                  <p className="muted">
                    None of these prove cheating. Watch each one and decide for yourself. They don't
                    change a score.
                  </p>
                </>
              ) : (
                <p>
                  {watched
                    ? 'Nothing stood out. RecruitVox notes long or repeated looks away, a hidden face, another face, and another tab or window.'
                    : "RecruitVox couldn't check this video, so please watch it yourself."}
                </p>
              )}
            </section>
          ) : null}
        </div>
        <div className="main">
          <Unreached
            interview={interview}
            name={candidate.name}
            talked={turns.length ? secondsAt(turns.at(-1)!.at) : 0}
          />
          <Overall interview={interview} path={`/candidates/${candidate.id}/interview`} />
          <Scores report={interview.report} timeButton={timeButton} />
          <section>
            <h2>Transcript</h2>
            {turns.length ? (
              inParts(turns).map(({ part, items }, group) => (
                <div key={group} className="part">
                  {part ? <h3>{part}</h3> : null}
                  <ol className="turns transcript">
                    {items.map((turn, index) => (
                      <li
                        key={index}
                        className={turn.speaker}
                        aria-current={turn === turns[saying] ? 'true' : undefined}
                      >
                        {timeButton(turn.at)}
                        <div>
                          <strong>
                            {turn.speaker === 'candidate' ? candidate.name : 'Interviewer'}
                          </strong>
                          <p>{turn.text}</p>
                        </div>
                      </li>
                    ))}
                  </ol>
                </div>
              ))
            ) : (
              <p>There is no transcript yet.</p>
            )}
          </section>
          <DeleteButton
            label="Delete interview"
            question="Delete the recording, the transcript and the report for good?"
          />
        </div>
      </div>
    </>
  )
}

/** The answers that a score rests on. */
function quotedTurns({ criteria }: Report, turns: Turn[]): number[] {
  const quoted = new Set(criteria.flatMap(({ quotes }) => quotes.map(({ at }) => at)))
  return turns.flatMap(({ speaker, at }, index) =>
    speaker === 'candidate' && quoted.has(at) ? [index] : [],
  )
}

type UnreachedProps = { interview: Interview; name: string; talked: number }

/** An interview that ended early says so, because its scores rest on less. */
function Unreached({ interview, name, talked }: UnreachedProps) {
  const { minutes, progress, broke_off } = interview
  const missed = progress.filter(({ reached }) => !reached).map(({ title }) => title)
  if (!missed.length && !broke_off) return null
  return (
    <p className="note">
      {broke_off ? 'A technical problem on our side ended this interview' : 'This interview ended'}{' '}
      after {Math.round(talked / 60)} of {minutes} minutes.
      {missed.length ? ` Not reached: ${missed.join(', ')}.` : null}
      {broke_off
        ? ` It was not ${name}'s fault. To try again, delete this interview and send a new link.`
        : null}
    </p>
  )
}

function length(seconds: number): string {
  if (seconds < 60) return seconds === 1 ? '1 second' : `${seconds} seconds`
  const minutes = Math.round(seconds / 60)
  return minutes === 1 ? '1 minute' : `${minutes} minutes`
}

/** A file recorded live doesn't say how long it is. Jumping to the end makes the browser look. */
function findLength(video: HTMLVideoElement) {
  if (video.duration !== Infinity) return
  video.addEventListener('durationchange', () => (video.currentTime = 0), { once: true })
  video.currentTime = Number.MAX_SAFE_INTEGER
}
