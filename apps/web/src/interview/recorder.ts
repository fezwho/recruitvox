import { RoomEvent, Track, type RemoteTrack, type Room } from 'livekit-client'
import { api, ApiError } from '../api'

const TYPES = ['video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4']
const PIECE_MS = 5000
const RETRY_MS = 2000
// How long to keep trying to send the last pieces once the call is over.
const PATIENCE_MS = 60_000

/**
 * Records the call in the candidate's browser: their camera, and both voices. A piece is sent
 * every few seconds, so that a crash loses very little.
 *
 * Returns a function that stops recording and answers whether everything arrived.
 */
export function recordCall(room: Room, token: string): () => Promise<boolean> {
  const audio = new AudioContext()
  const voices = audio.createMediaStreamDestination()
  const add = (track?: { mediaStreamTrack: MediaStreamTrack }) => {
    if (track)
      audio.createMediaStreamSource(new MediaStream([track.mediaStreamTrack])).connect(voices)
  }
  const addVoice = (track: RemoteTrack) => {
    if (track.kind === Track.Kind.Audio) add(track)
  }
  const me = room.localParticipant
  add(me.getTrackPublication(Track.Source.Microphone)?.track)
  for (const person of room.remoteParticipants.values())
    for (const { track } of person.trackPublications.values()) if (track) addVoice(track)
  room.on(RoomEvent.TrackSubscribed, addVoice)

  const camera = me.getTrackPublication(Track.Source.Camera)?.track?.mediaStreamTrack
  const recorder = new MediaRecorder(
    new MediaStream([...(camera ? [camera] : []), ...voices.stream.getAudioTracks()]),
    {
      mimeType: TYPES.find((type) => MediaRecorder.isTypeSupported(type)),
      videoBitsPerSecond: 600_000, // about 5 MB a minute with the sound
      audioBitsPerSecond: 64_000,
    },
  )

  let giveUpAt = Infinity
  async function send<T>(path: string, body: unknown): Promise<T> {
    for (;;) {
      try {
        return await api<T>(path, 'POST', body, token)
      } catch (error) {
        const refused = error instanceof ApiError && error.status < 500
        if (refused || Date.now() > giveUpAt) throw error
        await new Promise((resolve) => setTimeout(resolve, RETRY_MS))
      }
    }
  }

  const stopped = new Promise((resolve) => recorder.addEventListener('stop', resolve))
  recorder.start(PIECE_MS)
  const created = send<{ id: string }>('/interview/recordings', {
    media_type: recorder.mimeType.split(';')[0],
  })
  let offset = 0
  // One after the other, because the server adds each piece to the end of the file.
  let sent: Promise<unknown> = created
  recorder.addEventListener('dataavailable', ({ data }) => {
    if (!data.size) return
    const start = offset
    offset += data.size
    sent = sent.then(async () => {
      const { id } = await created
      await send(`/interview/recordings/${id}?offset=${start}`, data)
    })
    sent.catch((error) => console.error('Could not save the recording', error))
  })

  return async () => {
    giveUpAt = Date.now() + PATIENCE_MS
    room.off(RoomEvent.TrackSubscribed, addVoice)
    if (recorder.state !== 'inactive') recorder.stop()
    await stopped
    void audio.close()
    return sent.then(
      () => true,
      () => false,
    )
  }
}
