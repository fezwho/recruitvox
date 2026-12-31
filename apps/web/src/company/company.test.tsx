import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { routes } from '../App'

const ME = {
  id: 'me',
  name: 'Ada',
  email: 'ada@harbor.com',
  role: 'owner',
  company: { name: 'Harbor' },
}
const JOB = {
  id: 'job-1',
  title: 'Backend Developer',
  level: 'mid',
  interview_minutes: 20,
  description: 'Own the order service.',
  looking_for: [{ text: 'Reliable services', importance: 'must' }],
}

type Answer = [status: number, body?: unknown]
let answers: Record<string, Answer>
let sent: { call: string; body: unknown }[]

beforeEach(() => {
  sent = []
  answers = {
    'GET /me': [200, ME],
    'GET /jobs': [200, [JOB]],
    'GET /jobs/job-1': [200, JOB],
    'GET /team': [200, [ME, { ...ME, id: 'bo', name: 'Bo', role: 'viewer' }]],
    'GET /invites': [200, []],
  }
  vi.stubGlobal('fetch', async (url: string, { method = 'GET', body }: RequestInit) => {
    const call = `${method} ${url.replace('/api', '')}`
    sent.push({ call, body: body && JSON.parse(String(body)) })
    const [status, answer] = answers[call] ?? [404, { detail: 'Not found' }]
    return new Response(status === 204 ? null : JSON.stringify(answer), { status })
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.location.hash = ''
})

function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(<RouterProvider router={router} />)
  return router
}

const type = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
const bodyOf = (call: string) => sent.find((request) => request.call === call)?.body

async function logInFrom(path: string) {
  answers['GET /me'] = [401, { detail: 'Log in to continue' }]
  const router = open(path)
  await screen.findByLabelText('Work email')
  type('Work email', 'ada@harbor.com')
  type('Password', 'correct horse battery')
  return router
}

test('logged-out visitors log in and return to the page they wanted', async () => {
  answers['GET /jobs/job-1'] = [401, { detail: 'Log in to continue' }]
  answers['POST /login'] = [200, ME]
  const router = await logInFrom('/jobs/job-1')
  answers['GET /me'] = [200, ME]
  answers['GET /jobs/job-1'] = [200, JOB]
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
  expect(await screen.findByRole('heading', { name: 'Backend Developer' })).toBeTruthy()
  expect(router.state.location.pathname).toBe('/jobs/job-1')
})

test.each(['//evil.example', '/\\evil.example', 'https://evil.example'])(
  'logging in never leads to another website: %s',
  async (next) => {
    answers['POST /login'] = [200, ME]
    const router = await logInFrom(`/login?next=${encodeURIComponent(next)}`)
    answers['GET /me'] = [200, ME]
    fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/jobs'))
  },
)

test('a refused login shows the reason and keeps the form', async () => {
  answers['POST /login'] = [401, { detail: 'Wrong email or password' }]
  await logInFrom('/login')
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Wrong email or password')
  expect((screen.getByLabelText('Work email') as HTMLInputElement).value).toBe('ada@harbor.com')
})

test('posting a job sends every field, in order', async () => {
  answers['POST /jobs'] = [201, JOB]
  open('/jobs/new')
  await screen.findByLabelText('Job title')
  type('Job title', 'Backend Developer')
  type('Interview length in minutes', '25')
  type('Job description', 'Own the order service.')
  type('Quality or skill 1', 'Reliable services')
  fireEvent.click(screen.getByText('Add another'))
  type('Quality or skill 2', 'PostgreSQL')
  type('Importance 2', 'nice')
  fireEvent.click(screen.getByRole('button', { name: 'Post job' }))
  expect(await screen.findByRole('heading', { name: 'Backend Developer' })).toBeTruthy()
  expect(bodyOf('POST /jobs')).toEqual({
    title: 'Backend Developer',
    level: 'mid',
    interview_minutes: 25,
    description: 'Own the order service.',
    looking_for: [
      { text: 'Reliable services', importance: 'must' },
      { text: 'PostgreSQL', importance: 'nice' },
    ],
  })
})

test('a refused job keeps what was typed', async () => {
  answers['POST /jobs'] = [422, { detail: [{ loc: ['body', 'interview_minutes'] }] }]
  open('/jobs/new')
  await screen.findByLabelText('Job title')
  type('Job title', 'Backend Developer')
  fireEvent.submit(screen.getByLabelText('Job title').closest('form')!)
  expect((await screen.findByRole('alert')).textContent).toBe('Please check: interview minutes.')
  expect((screen.getByLabelText('Job title') as HTMLInputElement).value).toBe('Backend Developer')
})

test('deleting a job asks first', async () => {
  answers['DELETE /jobs/job-1'] = [204]
  const router = open('/jobs/job-1')
  fireEvent.click(await screen.findByText('Delete job'))
  expect(bodyOf('DELETE /jobs/job-1')).toBeUndefined()
  expect(screen.getByText('Delete this job for everyone in your team?')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Delete job' }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/jobs'))
  expect(sent.some(({ call }) => call === 'DELETE /jobs/job-1')).toBe(true)
})

test('viewers see jobs but no way to change them', async () => {
  answers['GET /me'] = [200, { ...ME, role: 'viewer' }]
  open('/jobs/job-1')
  expect(await screen.findByRole('heading', { name: 'Backend Developer' })).toBeTruthy()
  expect(screen.queryByText('Edit job')).toBeNull()
  expect(screen.queryByText('Delete job')).toBeNull()
  cleanup()
  open('/team')
  expect(await screen.findByText('Bo')).toBeTruthy()
  expect(screen.queryByText('Invite someone')).toBeNull()
})

test('an invite gives a link whose secret stays out of server logs', async () => {
  answers['POST /invites'] = [201, { token: 'secret' }]
  open('/team')
  await screen.findByText('Invite someone')
  type('Their work email', 'new@harbor.com')
  fireEvent.click(screen.getByText('Create invite link'))
  const link = (await screen.findByLabelText(/Send them this link/)) as HTMLInputElement
  expect(new URL(link.value).pathname).toBe('/join')
  expect(new URL(link.value).hash).toBe('#secret')
  expect(bodyOf('POST /invites')).toEqual({ email: 'new@harbor.com', role: 'recruiter' })
})

test('joining still works after a mistake', async () => {
  window.location.hash = '#secret'
  answers['POST /join/preview'] = [
    200,
    { company_name: 'Harbor', email: 'new@harbor.com', role: 'recruiter' },
  ]
  answers['POST /join'] = [422, { detail: [{ loc: ['body', 'password'] }] }]
  open('/join')
  await screen.findByRole('heading', { name: 'Join Harbor' })
  type('Your name', 'New')
  fireEvent.submit(screen.getByLabelText('Your name').closest('form')!)
  await screen.findByRole('alert')
  window.location.hash = ''
  answers['POST /join'] = [201, ME]
  sent = []
  type('Password', 'correct horse battery')
  fireEvent.submit(screen.getByLabelText('Your name').closest('form')!)
  expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeTruthy()
  expect(bodyOf('POST /join')).toEqual({
    token: 'secret',
    name: 'New',
    password: 'correct horse battery',
  })
})

test('a used invite link explains itself', async () => {
  answers['POST /join/preview'] = [404, { detail: 'This invite link has expired' }]
  open('/join')
  expect(await screen.findByText('This invite link has expired')).toBeTruthy()
})

test('light and dark can be switched, and the choice is remembered', async () => {
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  open('/')
  const button = await screen.findByLabelText('Switch between light and dark')
  fireEvent.click(button)
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(localStorage.getItem('theme')).toBe('dark')
  fireEvent.click(button)
  expect(document.documentElement.dataset.theme).toBe('light')
})
