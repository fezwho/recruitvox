export type Role = 'owner' | 'recruiter' | 'viewer'
export type Me = { id: string; name: string; email: string; role: Role; company: { name: string } }
export type Member = { id: string; name: string; email: string; role: Role }
export type Invite = { id: string; email: string; role: Role; expires_at: string }
export type JobSummary = { id: string; title: string; level: string; interview_minutes: number }
export type LookingFor = { text: string; importance: string }
export type Question = { text: string; good_answer: string }
export type Job = JobSummary & {
  description: string
  looking_for: LookingFor[]
  questions: Question[]
  approved: boolean
}
export type CandidateSummary = {
  id: string
  name: string
  email: string
  approved: boolean
  ready: boolean
}
export type Candidate = CandidateSummary & {
  job: { id: string; title: string; approved: boolean }
  cv_text: string
  questions: Question[]
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Call our API, with JSON or a form with a file. The login cookie travels along by itself. */
export async function api<T = void>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const json = body !== undefined && !(body instanceof FormData)
  const response = await fetch(`/api${path}`, {
    method,
    headers: json ? { 'Content-Type': 'application/json' } : undefined,
    body: json ? JSON.stringify(body) : (body as FormData | undefined),
  })
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, explain(data?.detail))
  return data
}

function explain(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const fields = detail.map(({ loc }) => String(loc.at(-1)).replaceAll('_', ' '))
    return `Please check: ${[...new Set(fields)].join(', ')}.`
  }
  return 'Something went wrong on our side. Please try again.'
}
