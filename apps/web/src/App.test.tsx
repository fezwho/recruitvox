import {
  act,
  cleanup,
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
} from '@testing-library/react'
import { DisconnectReason } from 'livekit-client'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Invitation } from './api'
import { routes } from './App'
import { toTurns } from './interview/turns'
import { useCountdown } from './interview/useCountdown'

const { session, listeners, performRpc, recordCall, stopRecording, useSession, watchCall } =
  vi.hoisted(() => {
    const listeners = new Set<(reason?: DisconnectReason) => void>()
    const performRpc = vi.fn()
    const session = {
      room: {
        on: (_: string, listener: () => void) => listeners.add(listener),
        once: (_: string, listener: () => void) => listeners.add(listener),
        off: (_: string, listener: () => void) => listeners.delete(listener),
        remoteParticipants: new Map([['ai', { identity: 'ai', isAgent: true }]]),
        localParticipant: { performRpc },
      },
      local: {},
      start: vi.fn(),
      end: vi.fn(),
    }
    return {
      session,
      listeners,
      performRpc,
      recordCall: vi.fn(),
      watchCall: vi.fn(),
      stopRecording: vi.fn(),
      useSession: vi.fn(() => session),
    }
  })

vi.mock('./interview/recorder', () => ({ recordCall }))
vi.mock('./interview/watch/watchCall', () => ({ watchCall }))
vi.mock('./interview/watch/watch', () => ({ loadFaceModel: async () => {} }))
vi.mock('./interview/useMicrophoneLevel', () => ({ useMicrophoneLevel: () => 0 }))
vi.mock('@livekit/components-react', () => ({
  useSession,
  useSessionContext: () => session,
  useSessionMessages: () => ({ messages: [] }),
  useAgent: () => ({ state: 'listening', attributes: { seconds_left: '240', part: 'Databases' } }),
  SessionProvider: ({ children }: { children: React.ReactNode }) => children,
  RoomAudioRenderer: () => null,
  useTrackVolume: () => 0,
  useTrackToggle: () => ({ buttonProps: {}, enabled: true }),
  VideoTrack: () => null,
}))

let invitation: Invitation
let fetched: ReturnType<typeof vi.fn>
const getUserMedia = vi.fn()
const stopTrack = vi.fn()

function open(path: string) {
  render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />)
}

async function joinInterview() {
  open('/interview')
  fireEvent.click(await screen.findByText('Turn on camera and microphone'))
  fireEvent.click(await screen.findByRole('checkbox'))
  fireEvent.click(screen.getByText('Join interview'))
}

async function joinInterviewWhen(answer: () => Response) {
  const invited = JSON.stringify(invitation)
  fetched.mockImplementation(async (url: string) =>
    url === '/api/interview' ? new Response(invited) : answer(),
  )
  await joinInterview()
}

/** The timer is drawn a moment before the call code listens to the room, so wait for both. */
async function inCall() {
  await screen.findByRole('timer')
  await waitFor(() => expect(watchCall).toHaveBeenCalled())
}

const disconnect = (reason: DisconnectReason) =>
  act(() => listeners.forEach((listener) => listener(reason)))

beforeEach(() => {
  vi.clearAllMocks()
  listeners.clear()
  session.start.mockResolvedValue(undefined)
  performRpc.mockResolvedValue('')
  stopRecording.mockResolvedValue(true)
  recordCall.mockReturnValue(stopRecording)
  watchCall.mockReturnValue(async () => {})
  invitation = {
    company: 'Harbor',
    role: 'Backend Developer',
    candidate: 'Alex Morgan',
    minutes: 4,
    parts: [
      { title: 'Opening', minutes: 1 },
      { title: 'Databases', minutes: 3 },
    ],
    about: 'We pay 50 to 60 thousand.',
    state: 'invited',
    broke_off: false,
  }
  fetched = vi.fn(async (url: string) =>
    url === '/api/interview'
      ? new Response(JSON.stringify(invitation))
      : new Response(JSON.stringify({ server_url: 'wss://x', participant_token: 'pass' })),
  )
  vi.stubGlobal('fetch', fetched)
  window.location.hash = '#secret'
  getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] })
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia } })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
  window.location.hash = ''
})

test('does not start an interview when the camera is refused', async () => {
  getUserMedia.mockRejectedValue(new DOMException('denied', 'NotAllowedError'))
  open('/interview')
  fireEvent.click(await screen.findByText('Turn on camera and microphone'))
  expect((await screen.findByRole('alert')).textContent).toContain('Allow both')
  expect(screen.queryByText('Join interview')).toBeNull()
  expect(session.start).not.toHaveBeenCalled()
})

test('joins with camera and microphone and shows the time left', async () => {
  await joinInterview()
  expect((await screen.findByRole('timer')).textContent).toBe('4:00 left')
  expect(screen.getByText('Databases')).toBeTruthy()
  const { tracks } = session.start.mock.calls[0][0]
  expect(tracks.camera.enabled).toBe(true)
  expect(tracks.microphone.enabled).toBe(true)
  expect(stopTrack).toHaveBeenCalled() // the preview releases the camera
})

test('hangs up and explains when the call cannot start', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  session.start.mockRejectedValue(new Error('503'))
  await joinInterview()
  expect((await screen.findByRole('alert')).textContent).toContain('Could not start')
  expect(session.end).toHaveBeenCalled()
})

test('the link opens the right interview, and its secret is sent as a header', async () => {
  open('/interview')
  expect(await screen.findByRole('heading', { name: 'Backend Developer' })).toBeTruthy()
  expect(screen.getByText(/for about 4 minutes/)).toBeTruthy()
  expect(screen.getByText('Databases').closest('li')!.textContent).toBe('Databases 3 min')
  expect(screen.getByText('We pay 50 to 60 thousand.')).toBeTruthy()
  const [url, { headers }] = fetched.mock.calls[0]
  expect(url).toBe('/api/interview')
  expect(headers.get('Authorization')).toBe('Bearer secret')
})

test('nobody joins without agreeing to be recorded', async () => {
  open('/interview')
  fireEvent.click(await screen.findByText('Turn on camera and microphone'))
  fireEvent.click(await screen.findByText('Join interview'))
  // LiveKit's hook asks for a pass by itself, so it must not even exist yet.
  expect(useSession).not.toHaveBeenCalled()
  expect(fetched).toHaveBeenCalledOnce() // reading the invitation
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByText('Join interview'))
  await screen.findByRole('timer')
  const [url, { body }] = fetched.mock.calls[1]
  expect([url, JSON.parse(body)]).toEqual(['/api/interview/start', { consent: true }])
})

test('a refused start says why', async () => {
  const detail = 'This interview is already finished'
  await joinInterviewWhen(() => new Response(JSON.stringify({ detail }), { status: 409 }))
  expect((await screen.findByRole('alert')).textContent).toBe(detail)
  expect(useSession).not.toHaveBeenCalled()
})

test('a room that closes before the interviewer arrives does not hang', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  session.start.mockReturnValue(new Promise(() => {}))
  await joinInterview()
  await waitFor(() => expect(session.start).toHaveBeenCalled())
  disconnect(DisconnectReason.ROOM_DELETED)
  expect((await screen.findByRole('alert')).textContent).toContain('Could not start')
  expect(recordCall).not.toHaveBeenCalled()
})

test('half a link explains itself', async () => {
  window.location.hash = ''
  open('/interview')
  expect(await screen.findByText('Open the whole link')).toBeTruthy()
  expect(fetched).not.toHaveBeenCalled()
})

test('a finished interview cannot be opened again', async () => {
  invitation.state = 'finished'
  open('/interview')
  expect(await screen.findByText('Interview finished')).toBeTruthy()
  expect(screen.queryByText('Turn on camera and microphone')).toBeNull()
})

test('when the interviewer ends the call, the recording is saved before the finished page', async () => {
  let saved: (all: boolean) => void
  stopRecording.mockReturnValue(new Promise((resolve) => (saved = resolve)))
  await joinInterview()
  await inCall()
  invitation.state = 'finished'
  disconnect(DisconnectReason.ROOM_DELETED)
  expect(await screen.findByText('Saving your interview')).toBeTruthy()
  await act(async () => saved(true))
  expect(await screen.findByText('Interview finished')).toBeTruthy()
})

test('a failure on our side is not blamed on the candidate', async () => {
  await joinInterview()
  await inCall()
  invitation = { ...invitation, state: 'finished', broke_off: true }
  disconnect(DisconnectReason.ROOM_DELETED)
  expect(await screen.findByText('The interview ended early')).toBeTruthy()
  expect(screen.getByText(/it was not your fault/)).toBeTruthy()
  expect(screen.queryByText('Interview finished')).toBeNull()
})

test('after a lost connection the candidate can join again', async () => {
  await joinInterview()
  await inCall()
  disconnect(DisconnectReason.SIGNAL_CLOSE)
  fireEvent.click(await screen.findByText('Join again'))
  expect(await screen.findByText('Turn on camera and microphone')).toBeTruthy()
  expect(stopRecording).toHaveBeenCalledOnce()
})

test('leaving asks first, then tells the interviewer', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  await joinInterview()
  await inCall()
  fireEvent.click(screen.getByText('Leave'))
  expect(performRpc).not.toHaveBeenCalled()
  confirm.mockReturnValue(true)
  fireEvent.click(screen.getByText('Leave'))
  await waitFor(() => expect(session.end).toHaveBeenCalled())
  expect(performRpc.mock.calls[0][0]).toMatchObject({ destinationIdentity: 'ai', method: 'leave' })
})

test('a candidate who cannot be seen is told, so they can fix it', async () => {
  let onFace: (visible: boolean) => void = () => {}
  watchCall.mockImplementation((_room, _token, callback) => {
    onFace = callback
    return async () => {}
  })
  await joinInterview()
  await inCall()
  act(() => onFace(false))
  expect(screen.getByText(/We can't see your face/)).toBeTruthy()
  act(() => onFace(true))
  expect(screen.queryByText(/We can't see your face/)).toBeNull()
})

test('the interview goes on in a browser that cannot record', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  recordCall.mockImplementation(() => {
    throw new Error('MediaRecorder is missing')
  })
  await joinInterview()
  expect(await screen.findByRole('timer')).toBeTruthy()
  expect(session.end).not.toHaveBeenCalled()
})

test('countdown starts when the total is known and stops at zero', () => {
  vi.useFakeTimers()
  const { result, rerender } = renderHook(({ total }) => useCountdown(total), {
    initialProps: { total: null as number | null },
  })
  expect(result.current).toBeNull()
  rerender({ total: 3 })
  act(() => vi.advanceTimersByTime(2000))
  expect(result.current).toBe(1)
  act(() => vi.advanceTimersByTime(5000))
  expect(result.current).toBe(0)
  // The interviewer waited for someone who lost the connection.
  rerender({ total: 60 })
  expect(result.current).toBe(60)
  act(() => vi.advanceTimersByTime(1000))
  expect(result.current).toBe(59)
})

test('example report highlights the words behind the chosen score', () => {
  open('/')
  fireEvent.click(screen.getByText('Takes ownership'))
  expect(document.querySelector('mark')?.textContent).toBe('I owned the fix.')
  fireEvent.click(screen.getByText('Weighs alternatives'))
  expect(document.querySelector('mark')).toBeNull()
  expect(screen.getByRole('status').textContent).toContain('no score instead of a guess')
})

test('the example plan follows the length you pick', () => {
  open('/')
  const practical = () => screen.getByText('Reliability', { selector: '.name' }).closest('li')!
  expect(practical().textContent).toBe('Reliability 5 min')
  fireEvent.click(screen.getByLabelText('45 minutes'))
  expect(practical().textContent).toBe('Reliability 17 min')
})

test('unknown addresses show a helpful page', () => {
  open('/nope')
  expect(screen.getByText("This page doesn't exist")).toBeTruthy()
})

test('transcript joins the pieces of one answer', () => {
  const turns = toTurns([
    { id: '1', type: 'agentTranscript', message: 'Are you ready?' },
    { id: '2', type: 'userTranscript', message: 'Yes.' },
    { id: '3', type: 'userTranscript', message: 'I am ready.' },
  ])
  expect(turns).toEqual([
    { id: '1', speaker: 'Interviewer', text: 'Are you ready?' },
    { id: '2', speaker: 'You', text: 'Yes. I am ready.' },
  ])
})
