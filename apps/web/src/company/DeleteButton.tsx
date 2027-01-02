import { useState } from 'react'
import { useFetcher } from 'react-router'
import { useCanEdit } from './session'

type Props = { label: string; question: string }

/** Asks first, then calls the page's own action. */
export default function DeleteButton({ label, question }: Props) {
  const fetcher = useFetcher<{ error: string }>()
  const [confirming, setConfirming] = useState(false)
  if (!useCanEdit()) return null
  if (!confirming) {
    return (
      <p>
        <button className="link muted" onClick={() => setConfirming(true)}>
          {label}
        </button>
      </p>
    )
  }
  return (
    <fetcher.Form method="post" className="actions">
      <p>{question}</p>
      <button className="button danger" disabled={fetcher.state !== 'idle'}>
        {label}
      </button>
      <button type="button" className="button quiet" onClick={() => setConfirming(false)}>
        Keep
      </button>
      {fetcher.data ? <p role="alert">{fetcher.data.error}</p> : null}
    </fetcher.Form>
  )
}
