import type { ReceivedMessage } from '@livekit/components-react'

export type Turn = { id: string; speaker: 'You' | 'Interviewer'; text: string }

/** Speech arrives in short pieces. Join each speaker's pieces into one turn. */
export function toTurns(messages: Pick<ReceivedMessage, 'id' | 'type' | 'message'>[]): Turn[] {
  const turns: Turn[] = []
  for (const { id, type, message } of messages) {
    const speaker = type === 'userTranscript' ? 'You' : 'Interviewer'
    const last = turns.at(-1)
    if (last?.speaker === speaker) last.text += ` ${message}`
    else turns.push({ id, speaker, text: message })
  }
  return turns
}
