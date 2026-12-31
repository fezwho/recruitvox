import type { Room } from 'livekit-client'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { recordCall } from './recorder'

class FakeRecorder extends EventTarget {
  static isTypeSupported = (type: string) => type === 'video/webm'
  static last: FakeRecorder
  mimeType = 'video/webm'
  state = 'inactive'
  constructor() {
    super()
    FakeRecorder.last = this
  }
  start() {
    this.state = 'recording'
  }
  stop() {
    this.state = 'inactive'
    this.give('last')
    this.dispatchEvent(new Event('stop'))
  }
  give(text: string) {
    this.dispatchEvent(Object.assign(new Event('dataavailable'), { data: new Blob([text]) }))
  }
}

class FakeAudio {
  createMediaStreamDestination = () => ({ stream: { getAudioTracks: () => [] } })
  close = vi.fn()
}

const room = {
  localParticipant: { getTrackPublication: () => undefined },
  remoteParticipants: new Map(),
  on: vi.fn(),
  off: vi.fn(),
} as unknown as Room

let calls: string[]
let respond: (path: string) => Response

beforeEach(() => {
  vi.useFakeTimers()
  calls = []
  respond = () => new Response(JSON.stringify({ id: 'r1' }))
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  vi.stubGlobal('AudioContext', FakeAudio)
  vi.stubGlobal('MediaStream', class {})
  vi.stubGlobal('fetch', async (url: string) => {
    calls.push(url.replace('/api/interview/', ''))
    return respond(url)
  })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

test('pieces arrive in order, and a failed piece is sent again before the next', async () => {
  const stop = recordCall(room, 'secret')
  let failures = 1
  respond = (url) =>
    url.includes('offset=0') && failures-- > 0
      ? new Response(null, { status: 502 })
      : new Response(JSON.stringify({ id: 'r1' }))
  FakeRecorder.last.give('12345')
  FakeRecorder.last.give('678')
  const saved = stop()
  await vi.runAllTimersAsync()
  expect(await saved).toBe(true)
  expect(calls).toEqual([
    'recordings',
    'recordings/r1?offset=0',
    'recordings/r1?offset=0',
    'recordings/r1?offset=5',
    'recordings/r1?offset=8',
  ])
})

test('says so when the recording is refused, and does not keep trying', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  respond = () => new Response(JSON.stringify({ detail: 'Not being recorded' }), { status: 409 })
  const saved = recordCall(room, 'secret')()
  await vi.runAllTimersAsync()
  expect(await saved).toBe(false)
  expect(calls).toEqual(['recordings'])
})
