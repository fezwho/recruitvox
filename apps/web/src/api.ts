import type { MomentKind } from './interview/watch/moments'

export type Role = 'owner' | 'recruiter' | 'viewer'
export type Me = {
  id: string
  name: string
  email: string
  email_confirmed: boolean
  role: Role
  company: { name: string }
}
export type Member = { id: string; name: string; email: string; role: Role }
export type Invite = { id: string; email: string; role: Role; expires_at: string }
export type JobSummary = { id: string; title: string; level: string; interview_minutes: number }
/** One line of the list of jobs. */
export type JobRow = JobSummary & { approved: boolean; candidates: number; interviewed: number }
export type LookingFor = { text: string; importance: string }
export type PartKind = 'opening' | 'topic' | 'practical' | 'closing'
export type Part = { id: string; kind: PartKind; title: string; minutes: number }
/** `part` is the ID of the part it belongs to. */
export type Question = { part: string; text: string; good_answer: string }
export type Job = JobSummary & {
  description: string
  looking_for: LookingFor[]
  /** Which of our ready-made questions about conditions are asked, and up to 3 of their own. */
  practical: string[]
  practical_own: string[]
  team_values: string
  tell_candidates: string
  parts: Part[]
  questions: Question[]
  approved: boolean
}
export type InterviewState = 'invited' | 'live' | 'interrupted' | 'finished' | 'expired'
export type InterviewSummary = {
  state: InterviewState
  expires_at: string
  finished_at: string | null
  /** `missing`: it failed, or the interview is older than reports. Null before the end. */
  report_state: 'writing' | 'ready' | 'missing' | null
  /** Out of 5. */
  score: number | null
}
export type Turn = {
  speaker: 'interviewer' | 'candidate'
  text: string
  at: string
  part?: string | null
}
export type Moment = { kind: MomentKind; at: string; seconds: number }
export type Quote = { text: string; at: string }
export type Report = {
  overall: number | null
  summary: string
  criteria: {
    text: string
    importance: string | null
    /** Null when the interview has no evidence. */
    score: number | null
    reason: string
    quotes: Quote[]
  }[]
  questions: { part?: string; text: string; asked: boolean; answer: string }[]
  /** Never scored. The first reports don't have them. */
  presentation?: { note: string; quotes: Quote[] } | null
  details?: {
    /** One of our ready-made questions, or the company's own words. */
    text: string
    status: 'answered' | 'declined' | 'missing'
    answer: string
    quotes: Quote[]
  }[]
}
export type Interview = InterviewSummary & {
  minutes: number
  /** Empty for the first interviews, which had no parts. */
  progress: { title: string; reached: boolean }[]
  /** A technical problem on our side ended the call. */
  broke_off: boolean
  transcript: Turn[] | null
  recordings: { id: string; started_at: string }[]
  /** Whether the candidate's browser could check the video. */
  watched: boolean
  moments: Moment[]
  report: Report | null
}
/** What a candidate sees of their own interview. */
export type Invitation = {
  company: string
  role: string
  candidate: string
  minutes: number
  parts: { title: string; minutes: number }[]
  /** What the company tells everyone, such as the pay range. */
  about: string
  state: InterviewState
  /** A technical problem on our side ended the call. */
  broke_off: boolean
}
/** `caught`: by the test inbox on the developer's computer, so nobody got the email. */
export type Delivery = 'sent' | 'caught' | 'failed'
export type SentLink = { token: string; emailed: Delivery }
export type CandidateSummary = {
  id: string
  name: string
  email: string
  approved: boolean
  ready: boolean
  interview: InterviewSummary | null
}
export type Candidate = CandidateSummary & {
  job: {
    id: string
    title: string
    interview_minutes: number
    approved: boolean
    parts: Part[]
  }
  cv_text: string
  questions: Question[]
  /** Every question in the order it is asked, and how many fit into the time of each part. */
  plan: {
    parts: {
      kind: PartKind
      title: string
      seconds: number
      questions: { text: string }[]
      fits: number
    }[]
  }
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/**
 * Call our API, with JSON, or with a form or file as it is. The login cookie travels along by
 * itself. Candidates have no login, and use the token from their link.
 */
export async function api<T = void>(
  path: string,
  method = 'GET',
  body?: unknown,
  token?: string,
): Promise<T> {
  const json = body !== undefined && !(body instanceof FormData || body instanceof Blob)
  const headers = new Headers()
  if (json) headers.set('Content-Type', 'application/json')
  if (body instanceof Blob) headers.set('Content-Type', 'application/octet-stream')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`/api${path}`, {
    method,
    headers,
    body: json ? JSON.stringify(body) : (body as FormData | Blob | undefined),
  })
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, explain(data?.detail))
  return data
}

function explain(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    // About the whole form, such as two topics with the same name. These are in plain words.
    const whole = detail.find(({ loc, msg }) => loc.length === 1 && msg)
    if (whole) return `${whole.msg.replace('Value error, ', '')}.`
    const fields = detail.map(({ loc }) => String(loc.at(-1)).replaceAll('_', ' '))
    return `Please check: ${[...new Set(fields)].join(', ')}.`
  }
  return 'Something went wrong on our side. Please try again.'
}
