import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import Logo from '../Logo'
import ThemeToggle from '../ThemeToggle'
import { useMicrophoneLevel } from './useMicrophoneLevel'

/**
 * Camera and microphone check. Joining is only possible once both work, so a refused camera
 * never starts (and bills) an interview.
 */
export default function Lobby({ onJoin, error }: { onJoin: () => void; error: string }) {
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
        <Link to="/" aria-label="Scanner home page">
          <Logo />
        </Link>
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
          <h1>Ready for your interview?</h1>
          <ul>
            <li>You'll talk with an AI interviewer, not a person.</li>
            <li>
              This demo uses a made-up backend job and CV. Play along, or say the CV isn't yours.
            </li>
            <li>Speak naturally. Pause to think, or interrupt it if you need to.</li>
            <li>A timer shows how long is left, and the interview ends by itself.</li>
            <li>
              Your voice and a transcript are recorded for testing. Your video isn't recorded.
            </li>
          </ul>
          {stream ? (
            <>
              <label className="mic">
                Say something to test your microphone
                <meter min={0} max={1} value={level} />
              </label>
              <button className="button" onClick={onJoin}>
                Join interview
              </button>
            </>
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
