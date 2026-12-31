import { useState } from 'react'
import type { Delivery } from '../api'

type Props = {
  link: string
  emailed?: Delivery
  to: string
  /** What else to know about this link. */
  note: string
}

/** A link that was emailed. It is shown once, with a button to copy it. */
export default function SecretLink({ link, emailed, to, note }: Props) {
  const [copied, setCopied] = useState('')
  return (
    <div className="secret-link">
      <label htmlFor="link">
        {describe(emailed, to)} {note}
      </label>
      <input id="link" value={link} readOnly onFocus={(event) => event.target.select()} />
      <button
        type="button"
        className="button quiet"
        onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(link))}
      >
        {copied === link ? 'Copied' : 'Copy link'}
      </button>
    </div>
  )
}

function describe(emailed: Delivery | undefined, to: string): string {
  if (emailed === 'sent') return `We emailed this link to ${to}.`
  if (emailed === 'caught') {
    return `Nothing was sent to ${to}, because real email is not set up here. The message is in the test inbox at http://localhost:8025.`
  }
  return `We couldn't send the email. Copy this link and send it to ${to} yourself.`
}
