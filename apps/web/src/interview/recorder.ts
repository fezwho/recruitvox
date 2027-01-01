import { RoomEvent, Track, type RemoteTrack, type Room } from 'livekit-client'
import { createSender } from './sender'

// MP4 with H.264 and AAC plays almost everywhere. Some browsers, such as the one inside VS Code,
// can't open WebM at all, but Firefox can't record anything else.
export const TYPES = [
  'video/mp4;codecs=avc1.42E01F,mp4a.40.2',
  'video/mp4;codecs=avc1.42E01F,opus',
  'video/webm;codecs=vp8,opus',
  'video/webm',
  'video/mp4',
]
const PIECE_MS = 5000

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

  const { send, callEnded } = createSender(token)
  const stopped = new Promise((resolve) => recorder.addEventListener('stop', resolve))
  recorder.start(PIECE_MS)
  const created = send<{ id: string }>('/interview/recordings', () => ({
    media_type: recorder.mimeType.split(';')[0],
  }))
  let offset = 0
  // One after the other, because the server adds each piece to the end of the file.
  let sent: Promise<unknown> = created
  recorder.addEventListener('dataavailable', ({ data }) => {
    if (!data.size) return
    const start = offset
    offset += data.size
    sent = sent.then(async () => {
      const { id } = await created
      await send(`/interview/recordings/${id}?offset=${start}`, () => data)
    })
    sent.catch((error) => console.error('Could not save the recording', error))
  })

  return async () => {
    callEnded()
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
