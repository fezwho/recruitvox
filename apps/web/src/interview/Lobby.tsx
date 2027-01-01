import { useEffect, useRef, useState } from 'react'
import type { Invitation } from '../api'
import Logo from '../Logo'
import ThemeToggle from '../ThemeToggle'
import { useMicrophoneLevel } from './useMicrophoneLevel'
import { loadFaceModel } from './watch/watch'

type Props = { invitation: Invitation; onJoin: () => void; joining: boolean; error: string }

/**
 * Camera and microphone check. Joining is only possible once both work, so a refused camera
 * never starts (and bills) an interview.
 */
export default function Lobby({ invitation, onJoin, joining, error }: Props) {
  const { company, role, candidate, minutes, parts, about, state } = invitation
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [asking, setAsking] = useState(false)
  const [refused, setRefused] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const level = useMicrophoneLevel(stream)

  useEffect(() => {
    if (!stream) return
    if (video.current) video.current.srcObject = stream
    return () => stream.getTracks().forEach((track) => track.stop())
  }, [stream])

  async function turnOn() {
    setRefused(false)
    setAsking(true)
    try {
      void loadFaceModel().catch(() => {}) // the call goes on without it
      setStream(await navigator.mediaDevices.getUserMedia({ audio: true, video: true }))
    } catch {
      setRefused(true)
    } finally {
      setAsking(false)
    }
  }

  return (
    <>
      <header className="bar">
        <Logo />
        <ThemeToggle />
      </header>
      <main className="lobby">
        <div className="preview tile">
          {stream ? (
            <video ref={video} autoPlay muted playsInline aria-label="Your camera preview" />
          ) : (
            <p>Your camera is off</p>
          )}
        </div>
        <div className="lobby-info">
          <div>
            <p className="muted">
              {candidate}, {company}
            </p>
            <h1>{role}</h1>
          </div>
          {state === 'live' ? (
            <p>Your interview is still running. Join again to continue.</p>
          ) : null}
          <ul>
            <li>You'll talk with an AI interviewer, not a person, for about {minutes} minutes.</li>
            <li>
              Speak naturally. Pause to think, or interrupt it if you need to. It may interrupt a
              long answer too, so that there is time for everything.
            </li>
            <li>
              AI scores what you say. Your accent and how you look don't count. A person at{' '}
              {company} reads the report and decides.
            </li>
            <li>Your camera stays on during the call.</li>
            <li>
              RecruitVox notes when you look away for long, leave this page, or can't be seen, and
              when another face appears. A person checks these notes, and they never change your
              score.
            </li>
            <li>If you lose the connection, open this link again within three minutes.</li>
          </ul>
          {parts.length ? (
            <table>
              <caption>What you'll talk about</caption>
              <tbody>
                {parts.map((part) => (
                  <tr key={part.title}>
                    <th scope="row">{part.title}</th>
                    <td>{part.minutes} min</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
          {about ? (
            <details>
              <summary>What {company} wants you to know</summary>
              <p>{about}</p>
            </details>
          ) : null}
          {stream ? (
            <form
              onSubmit={(event) => {
                event.preventDefault()
                onJoin()
              }}
            >
              <label className="mic">
                Say something to test your microphone
                <meter min={0} max={1} value={level} />
              </label>
              <label className="consent">
                <input type="checkbox" required />
                <span>
                  I agree that my video, my voice, a transcript and these notes are saved, that AI
                  scores my answers, and that {company} can see all of this.
                </span>
              </label>
              <button className="button" disabled={joining}>
                {joining ? 'Joining…' : 'Join interview'}
              </button>
            </form>
          ) : (
            <button className="button" onClick={turnOn} disabled={asking}>
              {asking ? 'Waiting for permission…' : 'Turn on camera and microphone'}
            </button>
          )}
          {(refused || error) && (
            <p role="alert">
              {refused
                ? "We can't reach your camera or microphone. Allow both in your browser, check no other app is using them, then try again."
                : error}
            </p>
          )}
        </div>
      </main>
    </>
  )
}
