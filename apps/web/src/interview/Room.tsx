import {
  useAgent,
  useSessionContext,
  useSessionMessages,
  useTrackToggle,
  VideoTrack,
} from '@livekit/components-react'
import { Track } from 'livekit-client'
import { useEffect, useMemo, useRef } from 'react'
import type { Invitation } from '../api'
import { Leave, Microphone } from '../icons'
import Logo from '../Logo'
import Progress from '../timeline/Progress'
import { clock } from '../timeline/times'
import { toTurns, type Turn } from './turns'
import { useCountdown } from './useCountdown'
import Voice from './Voice'

const STATE_LABELS: Record<string, string> = {
  listening: 'Listening to you',
  thinking: 'Thinking',
  speaking: 'Speaking',
  failed: 'The interviewer could not join. Please leave and try again.',
}

type Props = { parts: Invitation['parts']; onLeave: () => void; faceVisible: boolean }

export default function Room({ parts, onLeave, faceVisible }: Props) {
  const agent = useAgent()
  const camera = useSessionContext().local.cameraTrack
  const secondsLeft = useCountdown(Number(agent.attributes.seconds_left) || null)
  const { part } = agent.attributes
  const { messages } = useSessionMessages()
  // Stays the same while only the clock moves, so that the transcript can be scrolled.
  const turns = useMemo(() => toTurns(messages), [messages])

  return (
    <div className="room">
      <header className="bar">
        <Logo />
        <div className="call-progress">
          <p role="status">{part}</p>
          <Progress parts={parts} current={part} />
        </div>
        <p className="recording">Recording</p>
        {secondsLeft !== null && (
          <p role="timer" className={secondsLeft <= 45 ? 'ending' : undefined}>
            {clock(secondsLeft)} left
          </p>
        )}
      </header>

      <main>
        <h1 className="visually-hidden">Interview</h1>
        <section className="tile stage" aria-label="AI interviewer">
          <Voice track={agent.microphoneTrack} state={agent.state} />
          {/* So nobody has to remember the question. Screen readers have it in the transcript. */}
          <p className="question" aria-hidden="true">
            {turns.findLast(({ speaker }) => speaker === 'Interviewer')?.text}
          </p>
          <p role="status">{STATE_LABELS[agent.state] ?? 'Connecting to the interviewer…'}</p>
        </section>
        <section className="tile self" aria-label="You">
          {camera && !camera.publication.isMuted ? (
            <VideoTrack trackRef={camera} />
          ) : (
            <p>Your camera is off</p>
          )}
          <p role="status" className="hint">
            {faceVisible ? null : "We can't see your face. Check your light and camera."}
          </p>
        </section>
        <Transcript turns={turns} />
      </main>

      <footer className="controls">
        <MicrophoneToggle />
        <button className="button" onClick={onLeave}>
          <Leave />
          Leave
        </button>
      </footer>
    </div>
  )
}

function Transcript({ turns }: { turns: Turn[] }) {
  const list = useRef<HTMLOListElement>(null)

  useEffect(() => {
    // Keep the newest line in view.
    if (list.current) list.current.scrollTop = list.current.scrollHeight
  }, [turns])

  return (
    <section className="transcript" aria-labelledby="transcript-title">
      <h2 id="transcript-title">Transcript</h2>
      {/* Focusable, so it can be scrolled with the keyboard. */}
      <ol ref={list} tabIndex={0} aria-labelledby="transcript-title">
        {turns.length === 0 && <li className="muted">The conversation will appear here.</li>}
        {turns.map(({ id, speaker, text }) => (
          <li key={id}>
            <strong>{speaker}</strong>
            <p>{text}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

function MicrophoneToggle() {
  const { buttonProps, enabled } = useTrackToggle({ source: Track.Source.Microphone })
  return (
    <button {...buttonProps} className="button quiet toggle" data-on={enabled}>
      <Microphone on={enabled} />
      Mic {enabled ? 'on' : 'off'}
    </button>
  )
}
