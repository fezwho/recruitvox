import { api, type Delivery, type SentLink } from '../api'
import { attempt } from './session'

export type LinkResult = { error?: string; link?: string; emailed?: Delivery } | undefined

/** The action behind InterviewStatus. */
export function createLink(path: string, days: number) {
  return attempt<LinkResult>(async () => {
    const { token, emailed } = await api<SentLink>(`${path}/interview`, 'POST', { days })
    return { link: `${window.location.origin}/interview#${token}`, emailed }
  })
}
