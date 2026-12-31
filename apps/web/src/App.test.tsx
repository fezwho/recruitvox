import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { useCountdown } from './useCountdown'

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

vi.mock('@livekit/components-styles', () => ({}))
vi.mock('@livekit/components-react', () => ({
  useSession: () => session,
  useSessionContext: () => session,
  useSessionMessages: () => ({ messages: [] }),
  useAgent: () => ({ state: 'listening', attributes: { interview_seconds: '240' } }),
  SessionProvider: ({ children }: { children: React.ReactNode }) => children,
  RoomAudioRenderer: () => null,
  BarVisualizer: () => null,
  VideoTrack: () => null,
  TrackToggle: ({ children }: { children: React.ReactNode }) => <button>{children}</button>,
}))

const getUserMedia = vi.fn()

beforeEach(() => {
  vi.clearAllMocks()
  listeners.clear()
  session.start.mockResolvedValue(undefined)
  getUserMedia.mockResolvedValue({ getTracks: () => [] })
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia } })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

test('does not start an interview when the camera is refused', async () => {
  getUserMedia.mockRejectedValue(new DOMException('denied', 'NotAllowedError'))
  render(<App />)
  fireEvent.click(screen.getByText('Join interview'))
  expect((await screen.findByRole('alert')).textContent).toContain('allow your camera')
  expect(session.start).not.toHaveBeenCalled()
})

test('joins with camera and microphone and shows the time left', async () => {
  render(<App />)
  fireEvent.click(screen.getByText('Join interview'))
  expect((await screen.findByRole('timer')).textContent).toBe('4:00 left')
  const { tracks } = session.start.mock.calls[0][0]
  expect(tracks.camera.enabled).toBe(true)
  expect(tracks.microphone.enabled).toBe(true)
})

test('hangs up and explains when the call cannot start', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  session.start.mockRejectedValue(new Error('503'))
  render(<App />)
  fireEvent.click(screen.getByText('Join interview'))
  expect((await screen.findByRole('alert')).textContent).toContain('Could not start')
  expect(session.end).toHaveBeenCalled()
})

test('shows the finished page when the interviewer ends the call, then allows another', async () => {
  render(<App />)
  fireEvent.click(screen.getByText('Join interview'))
  await screen.findByRole('timer')
  act(() => listeners.forEach((listener) => listener()))
  expect(screen.getByText('Interview finished')).toBeTruthy()
  fireEvent.click(screen.getByText('Start another interview'))
  expect(screen.getByText('Join interview')).toBeTruthy()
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
