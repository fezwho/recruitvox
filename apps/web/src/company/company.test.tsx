import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { api } from '../api'
import { routes } from '../App'

const ME = {
  id: 'me',
  name: 'Ada',
  email: 'ada@harbor.com',
  email_confirmed: true,
  role: 'owner',
  company: { name: 'Harbor' },
}
const PARTS = [
  { id: 'opening', kind: 'opening', title: 'Opening', minutes: 5 },
  { id: 'topic-1', kind: 'topic', title: 'Databases', minutes: 5 },
  { id: 'topic-2', kind: 'topic', title: 'Reliability', minutes: 5 },
  { id: 'practical', kind: 'practical', title: 'Practical questions', minutes: 3 },
  { id: 'closing', kind: 'closing', title: "Candidate's questions", minutes: 2 },
]
const JOB = {
  id: 'job-1',
  title: 'Backend Developer',
  level: 'mid',
  interview_minutes: 20,
  description: 'Own the order service.',
  looking_for: [{ text: 'Reliable services', importance: 'must' }],
  practical: ['expected_salary', 'notice_period'],
  practical_own: ['Can you work on Saturdays?'],
  team_values: 'We say when we are stuck.',
  tell_candidates: 'We pay 50 to 60 thousand.',
  parts: PARTS,
  questions: [] as object[],
  approved: false,
}
const CANDIDATE = {
  id: 'alex',
  name: 'Alex Morgan',
  email: 'alex@mail.com',
  approved: false,
  ready: false,
  interview: null as object | null,
  job: {
    id: 'job-1',
    title: 'Backend Developer',
    interview_minutes: 20,
    approved: true,
    parts: PARTS,
  },
  cv_text: 'Moved one application to six services.',
  questions: [
    { part: 'topic-1', text: 'Why six services?', good_answer: 'Trade-offs.' },
    { part: 'topic-2', text: 'What broke?', good_answer: 'One incident.' },
  ],
  plan: {
    parts: [
      {
        kind: 'topic',
        title: 'Databases',
        seconds: 240,
        questions: [{ text: 'Asked of everyone' }, { text: 'Asked of Alex' }],
        fits: 1,
      },
    ],
  },
}

const INVITED = { state: 'invited', expires_at: '2027-01-10T12:00:00Z', finished_at: null }

type Answer = [status: number, body?: unknown]
let answers: Record<string, Answer>
let sent: { call: string; body: unknown }[]

beforeEach(() => {
  sent = []
  answers = {
    'GET /me': [200, ME],
    'GET /jobs': [200, [JOB]],
    'GET /jobs/job-1': [200, JOB],
    'GET /jobs/job-1/candidates': [200, []],
    'GET /candidates/alex': [200, CANDIDATE],
    'GET /team': [200, [ME, { ...ME, id: 'bo', name: 'Bo', role: 'viewer' }]],
    'GET /invites': [200, []],
  }
  vi.stubGlobal('fetch', async (url: string, { method = 'GET', body }: RequestInit) => {
    const call = `${method} ${url.replace('/api', '')}`
    sent.push({ call, body: typeof body === 'string' ? JSON.parse(body) : body })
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

test('signing up leads to the code from the email, and then to the jobs', async () => {
  answers['GET /me'] = [401, { detail: 'Log in to continue' }]
  answers['POST /signup'] = [201, { emailed: 'sent' }]
  answers['POST /confirm'] = [422, { detail: 'This code is wrong or has expired' }]
  const router = open('/signup')
  await screen.findByLabelText('Company')
  type('Company', 'Harbor')
  type('Your name', 'Ada')
  type('Work email', 'ada@harbor.com')
  type('Password', 'correct horse battery')
  answers['GET /me'] = [200, { ...ME, email_confirmed: false }]
  fireEvent.click(screen.getByRole('button', { name: 'Create account' }))
  expect((await screen.findByRole('status')).textContent).toContain('code to ada@harbor.com')
  type('Code', ' 123 456 ')
  fireEvent.click(screen.getByRole('button', { name: 'Confirm' }))
  expect((await screen.findByRole('alert')).textContent).toBe('This code is wrong or has expired')
  expect(bodyOf('POST /confirm')).toEqual({ code: '123456' })
  answers['POST /confirm'] = [204]
  answers['GET /me'] = [200, ME]
  fireEvent.click(screen.getByRole('button', { name: 'Confirm' }))
  expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeTruthy()
  expect(router.state.location.pathname).toBe('/jobs')
})

test('nobody gets past the code without entering it', async () => {
  const refused: Answer = [403, { detail: 'Confirm your email first' }]
  answers['GET /me'] = [200, { ...ME, email_confirmed: false }]
  answers['GET /jobs'] = refused
  answers['POST /confirm/send'] = [200, { emailed: 'sent' }]
  const router = open('/jobs')
  fireEvent.click(await screen.findByRole('button', { name: 'Send a new code' }))
  await waitFor(() => expect(screen.getByRole('status').textContent).toContain('a new 6-digit'))
  expect(router.state.location.pathname).toBe('/confirm')
})

test.each([
  ['failed', "We couldn't email ada@harbor.com"],
  ['caught', 'The code is in the test inbox'],
])('the code page says when the email did not arrive: %s', async (emailed, text) => {
  answers['GET /me'] = [200, { ...ME, email_confirmed: false }]
  open(`/confirm?emailed=${emailed}`)
  await screen.findByLabelText('Code')
  expect(screen.getByRole('status').textContent).toContain(text)
})

test('asking for a new password answers the same for everyone', async () => {
  answers['GET /me'] = [401, { detail: 'Log in to continue' }]
  answers['POST /password/forgot'] = [204]
  open('/login')
  fireEvent.click(await screen.findByRole('link', { name: 'Forgot your password?' }))
  const button = await screen.findByRole('button', { name: 'Email me a link' })
  type('Work email', 'a@b.com')
  fireEvent.click(button)
  expect(await screen.findByText(/If a@b.com has an account/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Email me a link' })).toBeNull()
})

test('a reset link sets a new password, and then you log in with it', async () => {
  window.location.hash = '#secret'
  answers['GET /me'] = [401, { detail: 'Log in to continue' }]
  answers['POST /password/reset/preview'] = [200, { email: 'ada@harbor.com' }]
  answers['POST /password/reset'] = [204]
  const router = open('/reset')
  expect(await screen.findByText(/This is for ada@harbor.com/)).toBeTruthy()
  type('Password', 'a much better password')
  fireEvent.click(screen.getByRole('button', { name: 'Change password' }))
  expect((await screen.findByRole('status')).textContent).toBe('Your password is changed.')
  expect(bodyOf('POST /password/reset')).toEqual({
    token: 'secret',
    password: 'a much better password',
  })
  expect(router.state.location.pathname).toBe('/login')
})

test('a used reset link says so before anyone types a password', async () => {
  const detail = 'This link has expired or was already used'
  answers['POST /password/reset/preview'] = [404, { detail }]
  open('/reset')
  expect(await screen.findByText(detail)).toBeTruthy()
})

test('posting a job sends every field, in order', async () => {
  answers['POST /jobs'] = [201, JOB]
  open('/jobs/new')
  await screen.findByLabelText('Job title')
  type('Job title', 'Backend Developer')
  fireEvent.click(screen.getByLabelText('30 minutes'))
  type('Job description', 'Own the order service.')
  type('Quality or skill 1', 'Reliable services')
  fireEvent.click(screen.getByText('Add another'))
  type('Quality or skill 2', 'PostgreSQL')
  type('Importance 2', 'nice')
  fireEvent.click(screen.getByLabelText('Location'))
  fireEvent.click(screen.getByText('Add your own practical question'))
  type('Your own practical question 1', 'Can you drive?')
  type(/How your team works/, 'We pair.')
  type(/What you tell candidates/, 'Four weeks of holiday.')
  fireEvent.click(screen.getByRole('button', { name: 'Post job' }))
  expect(await screen.findByRole('heading', { name: 'Backend Developer' })).toBeTruthy()
  expect(bodyOf('POST /jobs')).toEqual({
    title: 'Backend Developer',
    level: 'mid',
    interview_minutes: 30,
    description: 'Own the order service.',
    looking_for: [
      { text: 'Reliable services', importance: 'must' },
      { text: 'PostgreSQL', importance: 'nice' },
    ],
    // Nobody asks for the current salary unless the company chooses to.
    practical: ['next_job', 'expected_salary', 'notice_period'],
    practical_own: ['Can you drive?'],
    team_values: 'We pair.',
    tell_candidates: 'Four weeks of holiday.',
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

test('the list of jobs shows which ones need you', async () => {
  const row = { ...JOB, approved: false, candidates: 6, interviewed: 3 }
  answers['GET /jobs'] = [200, [row, { ...row, id: 'job-2', title: 'Designer', approved: true }]]
  open('/jobs')
  const cells = async (title: string) =>
    within((await screen.findByText(title)).closest('tr')!)
      .getAllByRole('cell')
      .map(({ textContent }) => textContent)
  expect(await cells('Backend Developer')).toEqual(['Needs approval', '20', '6', '3', ''])
  expect((await cells('Designer'))[0]).toBe('Approved')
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

test('a job shows how far each candidate is', async () => {
  const { id, name, email } = CANDIDATE
  answers['GET /jobs/job-1/candidates'] = [
    200,
    [
      { id, name, email, approved: true, ready: true, interview: null },
      {
        id: 'bo',
        name: 'Bo',
        email: 'bo@mail.com',
        approved: false,
        ready: false,
        interview: null,
      },
      {
        id: 'cy',
        name: 'Cy',
        email: 'cy@mail.com',
        approved: true,
        ready: true,
        interview: { ...INVITED, state: 'finished' },
      },
      ...[
        ['Di', 'ready', 4.2],
        ['Ed', 'ready', null],
        ['Flo', 'writing', null],
      ].map(([name, report_state, score]) => ({
        id: name,
        name,
        email: `${name}@mail.com`,
        approved: true,
        ready: true,
        interview: { ...INVITED, state: 'finished', report_state, score },
      })),
    ],
  ]
  open('/jobs/job-1')
  const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr')!.textContent
  expect(await rowOf('Alex Morgan')).toContain('Ready to interview')
  expect(await rowOf('Bo')).toContain('Questions need approval')
  expect(await rowOf('Cy')).toContain('Interview finished')
  expect(await rowOf('Di')).toContain('4.2 of 5')
  expect(await rowOf('Ed')).toContain('No score')
  expect(await rowOf('Flo')).toContain('Writing the report')
  const plan = screen.getByRole('heading', { name: 'Interview plan' }).closest('section')!
  expect(plan.textContent).toContain('No questions yet')
  expect(within(plan).getByRole('link', { name: 'Write the plan' })).toBeTruthy()
})

test('adding a candidate sends a form and opens the candidate', async () => {
  answers['POST /jobs/job-1/candidates'] = [201, CANDIDATE]
  const router = open('/jobs/job-1/candidates/new')
  await screen.findByLabelText('CV')
  type('Name', 'Alex Morgan')
  type('Email', 'alex@mail.com')
  // The test browser can't fill in a file, so skip its "required" check.
  fireEvent.submit(screen.getByLabelText('CV').closest('form')!)
  await waitFor(() => expect(router.state.location.pathname).toBe('/jobs/job-1/candidates/alex'))
})

test('a form is sent as it is, and not as JSON', async () => {
  answers['POST /anything'] = [204]
  const form = new FormData()
  await api('/anything', 'POST', form)
  expect(bodyOf('POST /anything')).toBe(form)
})

test('questions are drafted, then wait for approval', async () => {
  answers['GET /candidates/alex'] = [200, { ...CANDIDATE, questions: [] }]
  answers['POST /candidates/alex/questions/draft'] = [200, CANDIDATE]
  open('/jobs/job-1/candidates/alex')
  const draft = await screen.findByRole('button', { name: 'Draft questions' })
  answers['GET /candidates/alex'] = [200, CANDIDATE]
  fireEvent.click(draft)
  expect(((await screen.findByLabelText('Question 1')) as HTMLInputElement).value).toBe(
    'Why six services?',
  )
  expect(screen.getByRole('button', { name: 'Approve questions' })).toBeTruthy()
})

test('approving sends exactly what is on the screen, in that order', async () => {
  answers['PUT /candidates/alex/questions'] = [200, CANDIDATE]
  open('/jobs/job-1/candidates/alex')
  await screen.findByLabelText('Question 1')
  type('Question 2', 'What broke first?')
  // First into the topic above, and then past the question there.
  fireEvent.click(screen.getByLabelText('Move up question 2'))
  fireEvent.click(screen.getByLabelText('Move up question 2'))
  answers['GET /candidates/alex'] = [200, { ...CANDIDATE, approved: true, ready: true }]
  fireEvent.click(screen.getByRole('button', { name: 'Approve questions' }))
  expect(await screen.findByText(/ready for an interview/)).toBeTruthy()
  expect(screen.getByText('Change questions')).toBeTruthy()
  expect(screen.queryByLabelText('Question 1')).toBeNull()
  expect(bodyOf('PUT /candidates/alex/questions')).toEqual({
    approved: true,
    questions: [
      { part: 'topic-1', text: 'What broke first?', good_answer: 'One incident.' },
      { part: 'topic-1', text: 'Why six services?', good_answer: 'Trade-offs.' },
    ],
  })
})

test('AI can write one more question next to the ones on the screen', async () => {
  answers['POST /candidates/alex/questions/draft-one'] = [503, { detail: 'Please try again.' }]
  open('/jobs/job-1/candidates/alex')
  await screen.findByLabelText('Question 1')
  type('Question 1', 'Why not five?')
  expect(screen.queryByText('Draft with AI')).toBeNull()
  fireEvent.click(screen.getByLabelText('Add a question to Reliability'))
  fireEvent.click(screen.getByText('Draft with AI'))
  expect((await screen.findByRole('alert')).textContent).toBe('Please try again.')

  const drafted = { text: 'Who used it?', good_answer: 'A real user.' }
  answers['POST /candidates/alex/questions/draft-one'] = [200, drafted]
  fireEvent.click(screen.getByText('Draft with AI'))
  expect(await screen.findByDisplayValue('Who used it?')).toBe(screen.getByLabelText('Question 3'))
  expect(bodyOf('POST /candidates/alex/questions/draft-one')).toEqual({
    kind: 'topic',
    title: 'Reliability',
    written: ['Why not five?', 'What broke?'],
  })
  expect(screen.queryByRole('alert')).toBeNull()
  // What was typed is still there, and nothing was saved yet.
  expect(screen.getByDisplayValue('Why not five?')).toBeTruthy()
  expect(bodyOf('PUT /candidates/alex/questions')).toBeUndefined()
  fireEvent.click(screen.getByRole('button', { name: 'Approve questions' }))
  await waitFor(() =>
    expect(bodyOf('PUT /candidates/alex/questions')).toMatchObject({
      questions: [{ text: 'Why not five?' }, { text: 'What broke?' }, drafted],
    }),
  )
})

test('a candidate page shows every question, and which ones may not fit', async () => {
  open('/jobs/job-1/candidates/alex')
  expect(await screen.findByText(/limited to 4 for now. There may be no time/)).toBeTruthy()
  expect(screen.getByText('Asked of everyone').className).toBe('')
  expect(screen.getByText('Asked of Alex').className).toBe('muted')
})

const drafted = (part: string, text: string) => ({ part, text, good_answer: '' })
const PLANNED = {
  ...JOB,
  questions: [drafted('opening', 'What are you proud of?'), drafted('topic-2', 'What broke?')],
}

test('a plan is approved with its topics, minutes and questions', async () => {
  answers['GET /jobs/job-1'] = [200, PLANNED]
  answers['PUT /jobs/job-1/plan'] = [200, PLANNED]
  open('/jobs/job-1/questions')
  expect(await screen.findByText('The interview lasts 20 minutes in total.')).toBeTruthy()
  expect(screen.getByText(/Expected salary, Notice period or start date, Can you/)).toBeTruthy()
  type('Topic 1', 'Queues')
  type('Minutes for Queues', '9')
  expect(screen.getByText('The interview lasts 24 minutes in total.')).toBeTruthy()
  fireEvent.click(screen.getByLabelText('Move topic up, Reliability'))
  fireEvent.click(screen.getByText('Add a topic'))
  type('Topic 3', 'Security')
  fireEvent.click(screen.getByLabelText('Add a question to Security'))
  type('Question 3', 'Who may read what?')
  fireEvent.click(screen.getByRole('button', { name: 'Approve the plan' }))
  await waitFor(() => expect(bodyOf('PUT /jobs/job-1/plan')).toBeTruthy())
  const sentPlan = bodyOf('PUT /jobs/job-1/plan') as typeof PLANNED
  expect(sentPlan.approved).toBe(true)
  expect(sentPlan.parts.map(({ title, minutes }) => [title, minutes])).toEqual([
    ['Opening', 5],
    ['Reliability', 5],
    ['Queues', 9],
    ['Security', 5],
    ['Practical questions', 3],
    ["Candidate's questions", 2],
  ])
  expect(sentPlan.questions).toEqual([
    ...PLANNED.questions,
    drafted(sentPlan.parts[3].id, 'Who may read what?'),
  ])
})

test('removing a topic takes its questions along', async () => {
  answers['GET /jobs/job-1'] = [200, PLANNED]
  answers['PUT /jobs/job-1/plan'] = [
    422,
    { detail: [{ loc: ['body'], msg: 'Value error, Two parts have the same name' }] },
  ]
  open('/jobs/job-1/questions')
  fireEvent.click(await screen.findByLabelText('Remove topic and its questions, Reliability'))
  expect(screen.queryByLabelText(/^Remove topic/)).toBeNull() // one always stays
  fireEvent.click(screen.getByRole('button', { name: 'Save without approving' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Two parts have the same name.')
  const { parts, questions } = bodyOf('PUT /jobs/job-1/plan') as typeof PLANNED
  expect(parts.map(({ id }) => id)).toEqual(['opening', 'topic-1', 'practical', 'closing'])
  expect(questions).toEqual([PLANNED.questions[0]])
})

test('a failed save keeps the edits', async () => {
  answers['PUT /candidates/alex/questions'] = [500]
  open('/jobs/job-1/candidates/alex')
  await screen.findByLabelText('Question 1')
  type('Question 1', 'Why not five?')
  fireEvent.click(screen.getByRole('button', { name: 'Save without approving' }))
  await screen.findByRole('alert')
  expect((screen.getByLabelText('Question 1') as HTMLInputElement).value).toBe('Why not five?')
  expect(bodyOf('PUT /candidates/alex/questions')).toMatchObject({ approved: false })
})

test('leaving with unsaved questions asks first', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  const router = open('/jobs/job-1/candidates/alex')
  await screen.findByLabelText('Question 1')
  fireEvent.input(screen.getByLabelText('Question 1'), { target: { value: 'Why?' } })
  fireEvent.click(screen.getByRole('link', { name: 'Team' }))
  await waitFor(() => expect(confirm).toHaveBeenCalledOnce())
  expect(router.state.location.pathname).toBe('/jobs/job-1/candidates/alex')
  confirm.mockReturnValue(true)
  fireEvent.click(screen.getByRole('link', { name: 'Team' }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/team'))
})

test('a ready candidate is emailed a link that is shown once', async () => {
  const ready = { ...CANDIDATE, approved: true, ready: true }
  answers['GET /candidates/alex'] = [200, ready]
  answers['POST /candidates/alex/interview'] = [
    201,
    { ...INVITED, token: 'secret', emailed: 'sent' },
  ]
  open('/jobs/job-1/candidates/alex')
  fireEvent.change(await screen.findByLabelText('Link works for'), { target: { value: '14' } })
  type(/Extra time/, '25')
  expect(screen.getByText('25% more, 25 minutes')).toBeTruthy()
  answers['GET /candidates/alex'] = [200, { ...ready, interview: INVITED }]
  fireEvent.click(screen.getByRole('button', { name: 'Email interview link' }))
  const link = (await screen.findByLabelText(
    /We emailed this link to alex@mail.com/,
  )) as HTMLInputElement
  expect(new URL(link.value).pathname).toBe('/interview')
  expect(new URL(link.value).hash).toBe('#secret')
  expect(bodyOf('POST /candidates/alex/interview')).toEqual({ days: 14, extra_time: 25 })
  expect(await screen.findByText(/Waiting for Alex Morgan/)).toBeTruthy()
})

test('there is no link before the questions are approved, or while the interview runs', async () => {
  open('/jobs/job-1/candidates/alex')
  expect(await screen.findByText(/Before Alex Morgan can be interviewed/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: /link/ })).toBeNull()
  cleanup()
  const interview = { ...INVITED, state: 'live' }
  answers['GET /candidates/alex'] = [200, { ...CANDIDATE, approved: true, ready: true, interview }]
  open('/jobs/job-1/candidates/alex')
  expect(await screen.findByText(/being interviewed right now/)).toBeTruthy()
  expect(screen.queryByRole('button', { name: /link/ })).toBeNull()
})

test('a line of the transcript plays the recording from that moment', async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
  answers['GET /candidates/alex/interview'] = [
    200,
    {
      ...INVITED,
      state: 'finished',
      finished_at: '2027-01-05T10:04:00Z',
      transcript: [
        { speaker: 'interviewer', text: 'Hello Alex.', at: '2027-01-05T10:00:02Z' },
        { speaker: 'candidate', text: 'Back again.', at: '2027-01-05T10:02:10Z' },
        { speaker: 'candidate', text: 'I split it up.', at: '2027-01-05T10:00:32Z' },
      ],
      recordings: [
        { id: 'one', started_at: '2027-01-05T10:00:00Z' },
        { id: 'two', started_at: '2027-01-05T10:02:00Z' },
      ],
      watched: true,
      progress: [],
      broke_off: false,
      moments: [{ kind: 'looked_away', at: '2027-01-05T10:00:42Z', seconds: 8 }],
    },
  ]
  open('/jobs/job-1/candidates/alex/interview')
  const first = (await screen.findByLabelText('Recording, part 1 of 2')) as HTMLVideoElement
  const second = screen.getByLabelText('Recording, part 2 of 2') as HTMLVideoElement
  const times = screen.getAllByRole('button', { name: /Play from/ }).map((b) => b.textContent)
  expect(times).toEqual(['0:40', '0:00', '0:30', '2:08']) // one moment, then the transcript
  fireEvent.click(screen.getByRole('button', { name: 'Play from 0:30' }))
  expect(first.currentTime).toBe(32)
  expect(first.className).toBe('pinned')
  fireEvent.click(screen.getByRole('button', { name: 'Play from 2:08' }))
  expect(second.currentTime).toBe(10)
  expect([first.className, second.className]).toEqual(['', 'pinned'])
  expect(screen.getByText('for 8 seconds').closest('li')!.textContent).toContain('Looked away')
  fireEvent.click(screen.getByRole('button', { name: 'Play from 0:40' }))
  expect(first.currentTime).toBe(42)
  expect(play.mock.contexts).toEqual([first, second, first])
  const pause = vi.spyOn(HTMLMediaElement.prototype, 'pause').mockReturnValue()
  fireEvent.play(second)
  expect(pause.mock.contexts).toEqual([first])
})

const REPORT = {
  overall: 3.8,
  summary: 'Found a real cause.',
  criteria: [
    {
      text: 'Reliable services',
      importance: 'must',
      score: 4,
      reason: 'Specific and first-hand.',
      quotes: [{ text: 'I split it up', at: '2027-01-05T10:00:32Z' }],
    },
    { text: 'Kubernetes', importance: 'nice', score: null, reason: 'Never came up.', quotes: [] },
  ],
  questions: [
    { text: 'Why six services?', asked: true, answer: 'To deploy them apart.' },
    { text: 'What broke?', asked: false, answer: '' },
  ],
}
const FINISHED = {
  ...INVITED,
  state: 'finished',
  finished_at: '2027-01-05T10:04:00Z',
  transcript: [
    { speaker: 'interviewer', text: 'Hello Alex.', at: '2027-01-05T10:00:02Z' },
    { speaker: 'candidate', text: 'I split it up.', at: '2027-01-05T10:00:32Z' },
  ],
  recordings: [{ id: 'one', started_at: '2027-01-05T10:00:00Z' }],
  watched: true,
  progress: [],
  broke_off: false,
  moments: [],
  report: null as object | null,
  report_state: 'missing',
  score: null as number | null,
}
const PLANNED_REPORT = {
  ...REPORT,
  questions: [
    { part: 'Databases', text: 'Why six services?', asked: true, answer: 'To deploy them apart.' },
    { part: 'Reliability', text: 'What broke?', asked: false, answer: '' },
  ],
  presentation: { note: 'Answers directly.', quotes: [] },
  details: [
    {
      text: 'expected_salary',
      status: 'answered',
      answer: '55,000 a year',
      quotes: [{ text: 'fifty five', at: '2027-01-05T10:00:32Z' }],
    },
    { text: 'current_salary', status: 'declined', answer: '', quotes: [] },
    { text: 'Can you drive?', status: 'missing', answer: '', quotes: [] },
  ],
}
const READY = { ...FINISHED, report: REPORT, report_state: 'ready', score: 3.8 }
const showResult = (interview: object) => {
  answers['GET /candidates/alex/interview'] = [200, interview]
  return open('/jobs/job-1/candidates/alex/interview')
}

test('every score shows the words behind it, and plays them', async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
  showResult(READY)
  expect(await screen.findByText('3.8 of 5')).toBeTruthy()
  const scored = screen.getByRole('heading', { name: 'Reliable services' }).closest('li')!
  for (const text of ['4 of 5', 'Must have', 'Specific and first-hand.', 'I split it up']) {
    expect(scored.textContent).toContain(text)
  }
  fireEvent.click(within(scored).getByRole('button', { name: 'Play from 0:30' }))
  expect(play.mock.contexts.at(-1)).toBe(screen.getByLabelText('Recording'))
  expect((screen.getByLabelText('Recording') as HTMLVideoElement).currentTime).toBe(32)

  const unscored = screen.getByRole('heading', { name: 'Kubernetes' }).closest('li')!
  expect(unscored.textContent).toContain('No score')
  const notAsked = screen.getByRole('heading', { name: 'What broke?' }).closest('li')!
  expect(notAsked.textContent).toContain('Not asked')
  expect(screen.queryByRole('button', { name: 'Write the report' })).toBeNull()
})

test('the timeline moves the recording, and the transcript follows', async () => {
  showResult(READY)
  const slider = (await screen.findByLabelText('Position in the interview')) as HTMLInputElement
  const video = screen.getByLabelText('Recording') as HTMLVideoElement
  const spoken = () => document.querySelector('[aria-current="true"] p')?.textContent
  expect(spoken()).toBeUndefined() // nothing was played yet

  fireEvent.change(slider, { target: { value: '31' } })
  expect(video.currentTime).toBe(33) // the recording began two seconds before the first word
  expect(spoken()).toBe('I split it up.')
  expect(slider.getAttribute('aria-valuetext')).toBe('0:31')

  Object.defineProperty(video, 'paused', { value: false })
  video.currentTime = 10
  fireEvent.timeUpdate(video)
  expect(spoken()).toBe('Hello Alex.')
  expect(slider.value).toBe('8')
  // The answer that a score rests on stands out.
  expect(document.querySelectorAll('.speech .candidate.on')).toHaveLength(1)
})

test('a report shows what was agreed, what is not scored, and what was not reached', async () => {
  const at = '2027-01-05T10:12:02Z'
  showResult({
    ...READY,
    minutes: 20,
    progress: [
      { title: 'Databases', reached: true },
      { title: 'Reliability', reached: false },
    ],
    transcript: [
      { ...FINISHED.transcript[0], part: 'Opening' },
      { speaker: 'candidate', text: 'I split it up.', at, part: 'Databases' },
    ],
    report: PLANNED_REPORT,
  })
  expect(await screen.findByText(/ended after 12 of 20 minutes. Not reached: Rel/)).toBeTruthy()
  const rowOf = (name: string) => screen.getByRole('heading', { name }).closest('li')!.textContent
  expect(rowOf('Expected salary')).toContain('55,000 a year')
  expect(rowOf('Expected salary')).toContain('fifty five')
  expect(rowOf('Current salary')).toContain("Didn't want to say")
  expect(rowOf('Can you drive?')).toContain('No answer')
  expect(screen.getByText('Answers directly.')).toBeTruthy()
  // Once for the approved questions, and once in the transcript.
  expect(screen.getAllByRole('heading', { name: 'Databases' })).toHaveLength(2)
})

test('a call that broke off says whose fault it was', async () => {
  showResult({ ...READY, minutes: 20, broke_off: true })
  const note = await screen.findByText(/technical problem on our side/)
  expect(note.textContent).toContain("It was not Alex Morgan's fault")
})

test('without evidence, the report says so instead of showing a number', async () => {
  showResult({ ...READY, score: null, report: { ...REPORT, overall: null } })
  expect(await screen.findByText('No overall score')).toBeTruthy()
})

test('a missing report can be started, and appears when it is ready', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  try {
    showResult(FINISHED)
    const start = await screen.findByRole('button', { name: 'Write the report' })
    answers['POST /candidates/alex/interview/report'] = [204]
    answers['GET /candidates/alex/interview'] = [200, { ...FINISHED, report_state: 'writing' }]
    fireEvent.click(start)
    expect(await screen.findByText(/^Writing the report/)).toBeTruthy()
    answers['GET /candidates/alex/interview'] = [503, { detail: 'Down for a moment' }]
    await vi.advanceTimersByTimeAsync(3100)
    expect(screen.getByText(/^Writing the report/)).toBeTruthy()
    answers['GET /candidates/alex/interview'] = [200, READY]
    await vi.advanceTimersByTimeAsync(3100)
    expect(await screen.findByText('Found a real cause.')).toBeTruthy()
  } finally {
    vi.useRealTimers()
  }
  expect(sent.some(({ call }) => call.startsWith('DELETE'))).toBe(false)
})

test('viewers cannot start a report', async () => {
  answers['GET /me'] = [200, { ...ME, role: 'viewer' }]
  showResult(FINISHED)
  expect(await screen.findByText('There is no report of this interview yet.')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Write the report' })).toBeNull()
})

test('deleting an interview asks first', async () => {
  showResult(READY)
  fireEvent.click(await screen.findByRole('button', { name: 'Delete interview' }))
  answers['DELETE /candidates/alex/interview'] = [204]
  fireEvent.click(screen.getByRole('button', { name: 'Delete interview' }))
  await waitFor(() => expect(sent.at(-1)?.call).toBe('GET /candidates/alex'))
  expect(sent.some(({ call }) => call === 'DELETE /candidates/alex/interview')).toBe(true)
  expect(sent.some(({ call }) => call.startsWith('POST'))).toBe(false)
})

test('a recording that this browser cannot play is offered as a download', async () => {
  answers['GET /candidates/alex/interview'] = [
    200,
    {
      ...INVITED,
      state: 'finished',
      finished_at: '2027-01-05T10:04:00Z',
      transcript: [{ speaker: 'interviewer', text: 'Hello Alex.', at: '2027-01-05T10:00:02Z' }],
      recordings: [{ id: 'one', started_at: '2027-01-05T10:00:00Z' }],
      watched: true,
      progress: [],
      moments: [],
    },
  ]
  open('/jobs/job-1/candidates/alex/interview')
  fireEvent.error(await screen.findByLabelText('Recording'))
  expect(screen.getByRole('alert').textContent).toContain("This browser can't play the recording")
  const download = screen.getByRole('link', { name: 'download the recording' })
  expect(download.getAttribute('href')).toBe('/api/candidates/alex/interview/recordings/one')
  expect(screen.queryByRole('button', { name: /Play from/ })).toBeNull()
})

test.each([
  [true, /^Nothing stood out/],
  [false, "RecruitVox couldn't check this video, so please watch it yourself."],
])('no moments means little if the video was not checked: %s', async (watched, text) => {
  answers['GET /candidates/alex/interview'] = [
    200,
    {
      ...INVITED,
      state: 'finished',
      finished_at: '2027-01-05T10:04:00Z',
      transcript: [],
      recordings: [{ id: 'one', started_at: '2027-01-05T10:00:00Z' }],
      watched,
      progress: [],
      moments: [],
    },
  ]
  open('/jobs/job-1/candidates/alex/interview')
  expect(await screen.findByText(text)).toBeTruthy()
})

test('viewers read questions but cannot change them', async () => {
  answers['GET /me'] = [200, { ...ME, role: 'viewer' }]
  open('/jobs/job-1/candidates/alex')
  expect(await screen.findByText('Why six services?')).toBeTruthy()
  expect(screen.queryByRole('button', { name: /Approve|Draft|Change|Delete/ })).toBeNull()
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

test('when an email fails, the owner is told to send the invite link', async () => {
  answers['POST /invites'] = [201, { token: 'secret', emailed: 'failed' }]
  open('/team')
  await screen.findByText('Invite someone')
  type('Their work email', 'new@harbor.com')
  fireEvent.click(screen.getByText('Email invite'))
  const link = (await screen.findByLabelText(/couldn't send the email/)) as HTMLInputElement
  expect(new URL(link.value).pathname).toBe('/join')
  expect(new URL(link.value).hash).toBe('#secret')
  expect(bodyOf('POST /invites')).toEqual({ email: 'new@harbor.com', role: 'recruiter' })
})

test('nobody is told that an email was sent when it only reached the test inbox', async () => {
  answers['POST /invites'] = [201, { token: 'secret', emailed: 'caught' }]
  open('/team')
  await screen.findByText('Invite someone')
  type('Their work email', 'new@harbor.com')
  fireEvent.click(screen.getByText('Email invite'))
  expect(await screen.findByLabelText(/Nothing was sent to new@harbor.com/)).toBeTruthy()
  expect(screen.queryByText(/We emailed/)).toBeNull()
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
