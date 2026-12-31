import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { routes } from './App'
import { toTurns } from './interview/turns'
import { useCountdown } from './interview/useCountdown'

const { session, listeners } = vi.hoisted(() => {
  const listeners = new Set<() => void>()
  return {
    listeners,
    session: {
      room: {
        on: (_: string, listener: () => void) => listeners.add(listener),
        off: (_: string, listener: () => void) => listeners.delete(listener),
      },
      local: {},
      start: vi.fn(),
      end: vi.fn(),
    },
  }
})

vi.mock('./interview/useMicrophoneLevel', () => ({ useMicrophoneLevel: () => 0 }))
vi.mock('@livekit/components-react', () => ({
  useSession: () => session,
  useSessionContext: () => session,
  useSessionMessages: () => ({ messages: [] }),
  useAgent: () => ({ state: 'listening', attributes: { interview_seconds: '240' } }),
  SessionProvider: ({ children }: { children: React.ReactNode }) => children,
  RoomAudioRenderer: () => null,
  useTrackVolume: () => 0,
  useTrackToggle: () => ({ buttonProps: {}, enabled: true }),
  VideoTrack: () => null,
}))

const getUserMedia = vi.fn()
const stopTrack = vi.fn()

function open(path: string) {
  render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />)
}

async function joinInterview() {
  open('/interview')
  fireEvent.click(await screen.findByText('Turn on camera and microphone'))
  fireEvent.click(await screen.findByText('Join interview'))
}

beforeEach(() => {
  vi.clearAllMocks()
  listeners.clear()
  session.start.mockResolvedValue(undefined)
  getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] })
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia } })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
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

test('shows the finished page when the interviewer ends the call, then allows another', async () => {
  await joinInterview()
  await screen.findByRole('timer')
  act(() => listeners.forEach((listener) => listener()))
  expect(screen.getByText('Interview finished')).toBeTruthy()
  fireEvent.click(screen.getByText('Start another interview'))
  expect(screen.getByText('Turn on camera and microphone')).toBeTruthy()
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
})

test('home page leads to the interview', async () => {
  open('/')
  fireEvent.click(screen.getByText('Try a 4-minute interview'))
  expect(await screen.findByText('Ready for your interview?')).toBeTruthy()
})

test('example report highlights the words behind the chosen score', () => {
  open('/')
  fireEvent.click(screen.getByText('Takes ownership'))
  expect(document.querySelector('mark')?.textContent).toBe('I owned the fix.')
  fireEvent.click(screen.getByText('Weighs alternatives'))
  expect(document.querySelector('mark')).toBeNull()
  expect(screen.getByRole('status').textContent).toContain('no score instead of a guess')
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
