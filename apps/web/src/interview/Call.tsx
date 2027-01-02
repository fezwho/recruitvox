import { RoomAudioRenderer, SessionProvider, useSession } from '@livekit/components-react'
import { DisconnectReason, RoomEvent, TokenSource } from 'livekit-client'
import { useEffect, useRef, useState } from 'react'
import type { Invitation } from '../api'
import { recordCall } from './recorder'
import Room from './Room'
import { watchCall } from './watch/watchCall'

export type Pass = { server_url: string; participant_token: string }
type Props = {
  token: string
  pass: Pass
  parts: Invitation['parts']
  onFailed: () => void
  /** `saved` settles once the recording has been sent. `finished`: nobody lost the connection. */
  onEnded: (finished: boolean, saved: Promise<boolean>) => void
}

/** One connection to the interview room, from joining to hanging up. */
export default function Call({ token, pass, parts, onFailed, onEnded }: Props) {
  // useSession asks its source for a pass more often than it joins, also before and after the
  // call. So it gets a finished one, and only the Join button asks our server.
  const [source] = useState(() =>
    TokenSource.literal({ serverUrl: pass.server_url, participantToken: pass.participant_token }),
  )
  const session = useSession(source)
  const { room, start, end } = session
  const joining = useRef(false)
  const stopRecording = useRef<() => Promise<boolean>>(undefined)
  const [faceVisible, setFaceVisible] = useState(true)

  useEffect(() => {
    // React runs effects twice while developing. Joining must happen once.
    if (joining.current) return
    joining.current = true
    void join()

    async function join() {
      // start() waits for the interviewer, and would wait forever if the room closes first.
      const closed = new Promise<never>((_, reject) =>
        room.once(RoomEvent.Disconnected, () => reject(new Error('The call ended early'))),
      )
      closed.catch(() => {})
      try {
        const tracks = { microphone: { enabled: true }, camera: { enabled: true } }
        await Promise.race([start({ tracks }), closed])
        const stopRecorder = record()
        const stopWatching = watchCall(room, token, setFaceVisible)
        stopRecording.current = async () => {
          const [saved] = await Promise.all([stopRecorder(), stopWatching()])
          return saved
        }
      } catch (cause) {
        console.error(cause)
        await end()
        onFailed()
      }
    }

    /** The interview goes on, even in a browser that can't record. */
    function record() {
      try {
        return recordCall(room, token)
      } catch (cause) {
        console.error('Could not record the call', cause)
        return async () => false
      }
    }
  }, [room, start, end, token, onFailed])

  useEffect(() => {
    function onDisconnected(reason?: DisconnectReason) {
      if (!stopRecording.current) return // it never started, which join() handles
      const saved = stopRecording.current()
      stopRecording.current = undefined
      onEnded(
        reason === DisconnectReason.ROOM_DELETED || reason === DisconnectReason.CLIENT_INITIATED,
        saved,
      )
    }
    room.on(RoomEvent.Disconnected, onDisconnected)
    return () => {
      room.off(RoomEvent.Disconnected, onDisconnected)
    }
  }, [room, onEnded])

  async function leave() {
    const interviewer = [...room.remoteParticipants.values()].find(({ isAgent }) => isAgent)
    if (interviewer) {
      if (!window.confirm("End the interview? You can't come back to it.")) return
      // Tells the interviewer that this is on purpose. Otherwise it waits for them to come back.
      await room.localParticipant
        .performRpc({ destinationIdentity: interviewer.identity, method: 'leave', payload: '' })
        .catch(() => {})
    }
    await end()
  }

  return (
    <SessionProvider session={session}>
      <Room parts={parts} onLeave={leave} faceVisible={faceVisible} />
      <RoomAudioRenderer />
    </SessionProvider>
  )
}
