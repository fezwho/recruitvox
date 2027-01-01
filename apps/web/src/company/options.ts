import type { InterviewState } from '../api'
import type { MomentKind } from '../interview/watch/moments'

export const LEVELS: Record<string, string> = {
  junior: 'Junior',
  mid: 'Mid-level',
  senior: 'Senior',
}

export const IMPORTANCE: Record<string, string> = {
  must: 'Must have',
  important: 'Important',
  nice: 'Nice to have',
}

/** Questions about conditions. Their wording is in PRACTICAL_QUESTIONS in apps/api/app/plan.py. */
export const PRACTICAL: Record<string, string> = {
  next_job: 'What they want from their next job',
  expected_salary: 'Expected salary',
  notice_period: 'Notice period or start date',
  location: 'Location',
  working_hours: 'Working hours',
  right_to_work: 'Right to work',
  other_offers: 'Other offers or deadlines',
  current_salary: 'Current salary',
}

export const ROLES: Record<string, string> = {
  owner: 'Owner',
  recruiter: 'Recruiter',
  viewer: 'Viewer',
}

export const INTERVIEW_STATES: Record<InterviewState, string> = {
  invited: 'Waiting for the candidate',
  live: 'Interview in progress',
  interrupted: 'Interview interrupted',
  finished: 'Interview finished',
  expired: 'Link expired',
}

export const MOMENTS: Record<MomentKind, string> = {
  looked_away: 'Looked away',
  same_place: 'Kept looking at the same place away from the screen',
  no_face: 'Face not visible',
  another_face: 'Another face in view',
  left_page: 'Had another tab or window open',
}

export function outOfFive(score: number): string {
  return `${score} of 5`
}

export function day(date: string): string {
  return new Date(date).toLocaleDateString(undefined, { day: 'numeric', month: 'long' })
}
