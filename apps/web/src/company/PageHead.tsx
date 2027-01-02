import type { ReactNode } from 'react'
import { Link } from 'react-router'

type Props = {
  title: string
  /** The pages above this one: name and address. */
  trail?: [name: string, to: string][]
  note?: ReactNode
  /** What you can do on this page. */
  children?: ReactNode
}

export default function PageHead({ title, trail = [], note, children }: Props) {
  return (
    <div className="page-head">
      {trail.length ? (
        <nav aria-label="Breadcrumb">
          <ol>
            {trail.map(([name, to]) => (
              <li key={to}>
                <Link to={to}>{name}</Link>
              </li>
            ))}
          </ol>
        </nav>
      ) : null}
      <h1>{title}</h1>
      {children ? <div className="actions">{children}</div> : null}
      {note ? <p className="muted">{note}</p> : null}
    </div>
  )
}
