import { useState } from 'react'

type Props = { link: string; label: string }

/** A link that is shown once, with a button to copy it. */
export default function SecretLink({ link, label }: Props) {
  const [copied, setCopied] = useState('')
  return (
    <div className="secret-link">
      <label htmlFor="link">{label}</label>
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
