import { useTrackVolume, type TrackReference } from '@livekit/components-react'
import type { CSSProperties } from 'react'

/** The three bars of our logo, moving with the interviewer's voice. */
export default function Voice({ track, state }: { track?: TrackReference; state: string }) {
  const volume = useTrackVolume(track)
  return (
    <div
      className="voice"
      data-state={state}
      style={{ '--volume': Math.min(volume * 1.6, 1) } as CSSProperties}
      aria-hidden="true"
    >
      <span />
      <span />
      <span />
    </div>
  )
}
