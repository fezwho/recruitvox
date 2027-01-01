import {
  useAgent,
  useSessionContext,
  useSessionMessages,
  useTrackToggle,
  VideoTrack,
} from '@livekit/components-react'
import { Track } from 'livekit-client'
import { useEffect, useRef } from 'react'
import Logo from '../Logo'
import { toTurns } from './turns'
import { useCountdown } from './useCountdown'
import Voice from './Voice'

const STATE_LABELS: Record<string, string> = {
  listening: 'Listening to you',
  thinking: 'Thinking',
  speaking: 'Speaking',
  failed: 'The interviewer could not join. Please leave and try again.',
}

type Props = { onLeave: () => void; faceVisible: boolean }

export default function Room({ onLeave, faceVisible }: Props) {
  const agent = useAgent()
  const camera = useSessionContext().local.cameraTrack
  const secondsLeft = useCountdown(Number(agent.attributes.seconds_left) || null)

  return (
    <div className="room">
      <header className="bar">
        <Logo />
        <p className="muted">Recording</p>
        {secondsLeft !== null && (
          <p role="timer" className={secondsLeft <= 45 ? 'ending' : undefined}>
            {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, '0')} left
          </p>
        )}
      </header>

      <main>
        <h1 className="visually-hidden">Interview</h1>
        <section className="tile stage" aria-label="AI interviewer">
          <p role="status" className="part">
            {agent.attributes.part}
          </p>
          <Voice track={agent.microphoneTrack} state={agent.state} />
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
        <Transcript />
      </main>

      <footer className="controls">
        <MicrophoneToggle />
        <button className="button" onClick={onLeave}>
          Leave
        </button>
      </footer>
    </div>
  )
}

function Transcript() {
  const { messages } = useSessionMessages()
  const list = useRef<HTMLOListElement>(null)

  useEffect(() => {
    // Keep the newest line in view.
    if (list.current) list.current.scrollTop = list.current.scrollHeight
  }, [messages])

  return (
    <section className="transcript" aria-labelledby="transcript-title">
      <h2 id="transcript-title">Transcript</h2>
      {/* Focusable, so it can be scrolled with the keyboard. */}
      <ol ref={list} tabIndex={0} aria-labelledby="transcript-title">
        {messages.length === 0 && <li className="muted">The conversation will appear here.</li>}
        {toTurns(messages).map(({ id, speaker, text }) => (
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
      Mic {enabled ? 'on' : 'off'}
    </button>
  )
}
