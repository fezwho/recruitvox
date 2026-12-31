import {
  BarVisualizer,
  RoomAudioRenderer,
  SessionProvider,
  TrackToggle,
  useAgent,
  useSession,
  useSessionContext,
  useSessionMessages,
  VideoTrack,
} from '@livekit/components-react'
import '@livekit/components-styles'
import { RoomEvent, TokenSource, Track } from 'livekit-client'
import { useEffect, useRef, useState } from 'react'
import { useCountdown } from './useCountdown'

const tokenSource = TokenSource.custom(async () => {
  const response = await fetch('/api/interviews', { method: 'POST' })
  if (!response.ok) throw new Error(`Could not create the interview (${response.status})`)
  const details = await response.json()
  return { serverUrl: details.server_url, participantToken: details.participant_token }
})

type Phase = 'ready' | 'live' | 'ended'

/** Ask before connecting, so a refused camera never starts (and bills) an interview. */
async function checkCameraAndMicrophone() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: true })
  stream.getTracks().forEach((track) => track.stop())
}

export default function Interview({ onRestart }: { onRestart: () => void }) {
  const session = useSession(tokenSource)
  const [phase, setPhase] = useState<Phase>('ready')
  const [error, setError] = useState('')
  const { room, end } = session

  useEffect(() => {
    const onDisconnected = () => setPhase((now) => (now === 'live' ? 'ended' : now))
    room.on(RoomEvent.Disconnected, onDisconnected)
    return () => {
      room.off(RoomEvent.Disconnected, onDisconnected)
    }
  }, [room])

  async function join() {
    setError('')
    try {
      await checkCameraAndMicrophone()
    } catch {
      setError('Please allow your camera and microphone, then try again.')
      return
    }
    setPhase('live')
    try {
      await session.start({
        tracks: {
          microphone: { enabled: true },
          camera: { enabled: true },
        },
      })
    } catch (cause) {
      console.error(cause)
      await end()
      setPhase('ready')
      setError('Could not start the interview. Please try again.')
    }
  }

  if (phase === 'ended') {
    return (
      <main>
        <h1>Interview finished</h1>
        <p>Thank you for your time.</p>
        <button onClick={onRestart}>Start another interview</button>
      </main>
    )
  }

  if (phase === 'ready') {
    return (
      <main>
        <h1>The Scanner</h1>
        <p>
          You'll have a short video interview with an AI interviewer. Speak naturally, and interrupt
          if you need to.
        </p>
        <button onClick={join}>Join interview</button>
        {error && <p role="alert">{error}</p>}
      </main>
    )
  }

  return (
    <SessionProvider session={session}>
      <LiveInterview onLeave={end} />
      <RoomAudioRenderer />
    </SessionProvider>
  )
}

const STATE_LABELS: Record<string, string> = {
  listening: 'Listening',
  thinking: 'Thinking',
  speaking: 'Speaking',
  failed: 'The interviewer could not join. Please leave and try again.',
}

function LiveInterview({ onLeave }: { onLeave: () => void }) {
  const agent = useAgent()
  const { messages } = useSessionMessages()
  const camera = useSessionContext().local.cameraTrack
  const totalSeconds = Number(agent.attributes.interview_seconds) || null
  const secondsLeft = useCountdown(totalSeconds)

  const transcript = useRef<HTMLOListElement>(null)
  useEffect(() => {
    // Keep the newest line in view.
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight
  }, [messages])

  return (
    <main className="call">
      <header>
        <h1>Interview</h1>
        {secondsLeft !== null && (
          <p role="timer" className={secondsLeft <= 45 ? 'ending' : undefined}>
            {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, '0')} left
          </p>
        )}
      </header>

      <div className="tiles">
        <section aria-label="AI interviewer">
          <BarVisualizer track={agent.microphoneTrack} state={agent.state} barCount={5} />
          <p role="status">{STATE_LABELS[agent.state] ?? 'Connecting to the interviewer…'}</p>
        </section>
        <section aria-label="You">
          {camera && !camera.publication.isMuted ? (
            <VideoTrack trackRef={camera} />
          ) : (
            <p>Your camera is off</p>
          )}
        </section>
      </div>

      <ol ref={transcript} className="transcript" aria-label="Transcript">
        {messages.map((message) => (
          <li key={message.id}>
            <strong>{message.type === 'userTranscript' ? 'You' : 'Interviewer'}:</strong> {message.message}
          </li>
        ))}
      </ol>

      <footer>
        <TrackToggle source={Track.Source.Microphone}>Microphone</TrackToggle>
        <TrackToggle source={Track.Source.Camera}>Camera</TrackToggle>
        <button onClick={onLeave}>Leave</button>
      </footer>
    </main>
  )
}
