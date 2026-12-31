import { RoomAudioRenderer, SessionProvider, useSession } from '@livekit/components-react'
import { RoomEvent, TokenSource } from 'livekit-client'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import Lobby from './Lobby'
import Room from './Room'

const tokenSource = TokenSource.custom(async () => {
  const response = await fetch('/api/interviews', { method: 'POST' })
  if (!response.ok) throw new Error(`Could not create the interview (${response.status})`)
  const details = await response.json()
  return { serverUrl: details.server_url, participantToken: details.participant_token }
})

type Phase = 'ready' | 'live' | 'ended'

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
    setPhase('live')
    try {
      await session.start({
        tracks: { microphone: { enabled: true }, camera: { enabled: true } },
      })
    } catch (cause) {
      console.error(cause)
      await end()
      setPhase('ready')
      setError('Could not start the interview. Please try again.')
    }
  }

  if (phase === 'ready') return <Lobby onJoin={join} error={error} />

  if (phase === 'ended') {
    return (
      <main className="message">
        <h1>Interview finished</h1>
        <p>Thank you for your time. You can close this page now.</p>
        <div className="actions">
          <button className="button primary" onClick={onRestart}>
            Start another interview
          </button>
          <Link className="button quiet" to="/">
            Go to the home page
          </Link>
        </div>
      </main>
    )
  }

  return (
    <SessionProvider session={session}>
      <Room onLeave={end} />
      <RoomAudioRenderer />
    </SessionProvider>
  )
}
