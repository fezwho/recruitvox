import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('shows that the server is running', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 200 })))
  render(<App />)
  expect(await screen.findByText('Server and database are running.')).toBeTruthy()
})

test('shows a problem when the database is down', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 503 })))
  render(<App />)
  expect(await screen.findByText('The server or database is not reachable.')).toBeTruthy()
})

test('shows a problem when the server cannot be reached', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
  render(<App />)
  expect(await screen.findByText('The server or database is not reachable.')).toBeTruthy()
})
