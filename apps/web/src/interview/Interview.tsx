import { useCallback, useState } from 'react'
import { api, ApiError, type Invitation } from '../api'
import Call, { type Pass } from './Call'
import Lobby from './Lobby'

type Phase = 'ready' | 'joining' | 'live' | 'saving' | 'finished' | 'interrupted'
type Props = { token: string; invitation: Invitation; onRejoin: () => void }

const NOT_STARTED = 'Could not start the interview. Please try again.'

export default function Interview({ token, invitation, onRejoin }: Props) {
  const [phase, setPhase] = useState<Phase>(invitation.state === 'finished' ? 'finished' : 'ready')
  const [pass, setPass] = useState<Pass | null>(null)
  const [error, setError] = useState('')

  /** Only runs after the candidate agreed to be recorded, because the server notes that down. */
  async function join() {
    setError('')
    setPhase('joining')
    try {
      setPass(await api<Pass>('/interview/start', 'POST', { consent: true }, token))
      setPhase('live')
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : NOT_STARTED)
      setPhase('ready')
    }
  }

  const onFailed = useCallback(() => {
    setError(NOT_STARTED)
    setPhase('ready')
  }, [])

  const onEnded = useCallback(
    async (finished: boolean, saved: Promise<boolean>) => {
      if (!finished) {
        // The interviewer waits only a minute, so don't make them wait for the upload.
        setPhase('interrupted')
        return
      }
      setPhase('saving')
      await saved
      setPhase((await isFinished(token)) ? 'finished' : 'interrupted')
    },
    [token],
  )

  if (phase === 'live' && pass) {
    return <Call token={token} pass={pass} onFailed={onFailed} onEnded={onEnded} />
  }

  if (phase === 'ready' || phase === 'joining') {
    return (
      <Lobby invitation={invitation} onJoin={join} joining={phase === 'joining'} error={error} />
    )
  }

  return (
    <main className="message">
      {phase === 'saving' ? (
        <>
          <h1>Saving your interview</h1>
          <p role="status">Please keep this page open for a moment.</p>
        </>
      ) : phase === 'finished' ? (
        <>
          <h1>Interview finished</h1>
          <p>
            Thank you for your time. {invitation.company} can now see your interview. You can close
            this page.
          </p>
        </>
      ) : (
        <>
          <h1>The call was interrupted</h1>
          <p>Join again to continue. If you come back within a minute, you keep your place.</p>
          <button className="button" onClick={onRejoin}>
            Join again
          </button>
        </>
      )}
    </main>
  )
}

/** The interviewer hands in the transcript a few seconds after the call. */
async function isFinished(token: string): Promise<boolean> {
  for (let attempt = 0; attempt < 10; attempt++) {
    const invitation = await api<Invitation>('/interview', 'GET', undefined, token).catch(
      () => null,
    )
    if (invitation?.state === 'finished') return true
    await new Promise((resolve) => setTimeout(resolve, 1500))
  }
  return false
}
