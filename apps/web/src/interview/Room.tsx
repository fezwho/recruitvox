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

export default function Room({ onLeave }: { onLeave: () => void }) {
  const agent = useAgent()
  const camera = useSessionContext().local.cameraTrack
  const secondsLeft = useCountdown(Number(agent.attributes.interview_seconds) || null)

  return (
    <div className="room">
      <header className="bar">
        <Logo />
        {secondsLeft !== null && (
          <p role="timer" className={secondsLeft <= 45 ? 'ending' : undefined}>
            {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, '0')} left
          </p>
        )}
      </header>

      <main>
        <h1 className="visually-hidden">Interview</h1>
        <section className="tile stage" aria-label="AI interviewer">
          <Voice track={agent.microphoneTrack} state={agent.state} />
          <p role="status">{STATE_LABELS[agent.state] ?? 'Connecting to the interviewer…'}</p>
        </section>
        <section className="tile self" aria-label="You">
          {camera && !camera.publication.isMuted ? (
            <VideoTrack trackRef={camera} />
          ) : (
            <p>Your camera is off</p>
          )}
        </section>
        <Transcript />
      </main>

      <footer className="controls">
        <Toggle source={Track.Source.Microphone} name="Mic" />
        <Toggle source={Track.Source.Camera} name="Camera" />
        <button className="button leave" onClick={onLeave}>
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
        {messages.length === 0 && <li className="empty">The conversation will appear here.</li>}
        {toTurns(messages).map(({ id, speaker, text }) => (
          <li key={id} className={speaker === 'You' ? 'you' : undefined}>
            <strong>{speaker}</strong>
            <p>{text}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

type ToggleProps = { source: Track.Source.Microphone | Track.Source.Camera; name: string }

function Toggle({ source, name }: ToggleProps) {
  const { buttonProps, enabled } = useTrackToggle({ source })
  return (
    <button {...buttonProps} className="button quiet toggle" data-on={enabled}>
      {name} {enabled ? 'on' : 'off'}
    </button>
  )
}
