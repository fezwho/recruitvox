import { useEffect, useRef, useState } from 'react'
import type { Invitation } from '../api'
import Logo from '../Logo'
import ThemeToggle from '../ThemeToggle'
import Schedule from '../timeline/Schedule'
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
      <header className="bar page-bar">
        <Logo />
        <ThemeToggle />
      </header>
      <main className="lobby">
        <div className="lobby-head">
          <h1>{role}</h1>
          <p className="muted">
            Interview for {candidate} at {company}
          </p>
        </div>

        <div className="lobby-join">
          <div className="preview tile">
            {stream ? (
              <video ref={video} autoPlay muted playsInline aria-label="Your camera preview" />
            ) : (
              <p>Your camera is off</p>
            )}
          </div>
          {state === 'live' ? (
            <p>Your interview is still running. Join again to continue.</p>
          ) : null}
          {(refused || error) && (
            <p role="alert">
              {refused
                ? "We can't reach your camera or microphone. Allow both in your browser, check no other app is using them, then try again."
                : error}
            </p>
          )}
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
              <button className="button large" disabled={joining}>
                {joining ? 'Joining…' : 'Join interview'}
              </button>
            </form>
          ) : (
            <button className="button large" onClick={turnOn} disabled={asking}>
              {asking ? 'Waiting for permission…' : 'Turn on camera and microphone'}
            </button>
          )}
        </div>

        <div className="lobby-info">
          {parts.length ? (
            <section>
              <h2>What you'll talk about</h2>
              <Schedule parts={parts} />
            </section>
          ) : null}
          <section>
            <h2>Good to know</h2>
            <ul>
              <li>
                You'll talk with an AI interviewer, not a person, for about {minutes} minutes.
              </li>
              <li>
                Speak naturally. Pause to think, or interrupt it if you need to. It may interrupt a
                long answer too, so that there is time for everything.
              </li>
              <li>
                AI scores what you say. Your accent and how you look don't count. A person at{' '}
                {company} reads the report and decides.
              </li>
              <li>
                Your camera stays on during the call. RecruitVox notes when you look away for long,
                leave this page, or can't be seen, and when another face appears. A person checks
                these notes, and they never change your score.
              </li>
              <li>If you lose the connection, open this link again within three minutes.</li>
            </ul>
          </section>
          {about ? (
            <details>
              <summary>What {company} wants you to know</summary>
              <p>{about}</p>
            </details>
          ) : null}
        </div>
      </main>
    </>
  )
}
