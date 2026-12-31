import { Track, type Room } from 'livekit-client'
import { createSender } from '../sender'
import { watchCamera } from './watch'

/**
 * Tells our server about moments in the call that a person should check.
 *
 * Returns a function that stops, and settles once everything was sent.
 */
export function watchCall(
  room: Room,
  token: string,
  onFace: (visible: boolean) => void,
): () => Promise<void> {
  const camera = room.localParticipant.getTrackPublication(Track.Source.Camera)?.track
  if (!camera) return async () => {}
  const { send, callEnded } = createSender(token)
  const sent: Promise<void>[] = []
  const report = (path: string, body?: () => unknown) =>
    sent.push(send(path, body).catch((error) => console.error('Could not report', error)))

  const stop = watchCamera(camera.mediaStreamTrack, {
    onFace,
    onWorking: () => report('/interview/watched'),
    onMoment({ kind, start, end }) {
      const id = crypto.randomUUID()
      report('/interview/moments', () => ({
        id,
        kind,
        seconds_ago: (performance.now() - start) / 1000,
        seconds: Math.round((end - start) / 1000),
      }))
    },
  })

  return async () => {
    callEnded()
    stop()
    await Promise.all(sent)
  }
}
