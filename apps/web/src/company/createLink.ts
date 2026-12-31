import { api } from '../api'
import { attempt } from './session'

export type LinkResult = { error?: string; link?: string } | undefined

/** The action behind InterviewStatus. */
export function createLink(path: string, days: number) {
  return attempt<LinkResult>(async () => {
    const { token } = await api<{ token: string }>(`${path}/interview`, 'POST', { days })
    return { link: `${window.location.origin}/interview#${token}` }
  })
}
