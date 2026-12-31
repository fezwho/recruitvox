import { useState, type ReactNode } from 'react'

type Props = { link: string; label: string; children?: ReactNode }

/** A link that is shown once, with a button to copy it. */
export default function SecretLink({ link, label, children }: Props) {
  const [copied, setCopied] = useState('')
  return (
    <div className="secret-link">
      <label htmlFor="link">{label}</label>
      <input id="link" value={link} readOnly onFocus={(event) => event.target.select()} />
      <div className="actions">
        <button
          type="button"
          className="button"
          onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(link))}
        >
          {copied === link ? 'Copied' : 'Copy link'}
        </button>
        {children}
      </div>
    </div>
  )
}
