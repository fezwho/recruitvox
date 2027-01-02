import type { PartKind } from '../api'
import './timeline.css'

type Slot = { title: string; minutes: number; kind?: PartKind }

/** The plan of an interview. Each part is as tall as it is long. */
export default function Schedule({ parts }: { parts: Slot[] }) {
  return (
    <ol className="schedule">
      {parts.map(({ title, minutes, kind }, index) => (
        <li key={index} data-kind={kind} style={{ flexGrow: minutes }}>
          <span className="name">{title || 'New topic'}</span>{' '}
          <span className="length">{minutes} min</span>
        </li>
      ))}
    </ol>
  )
}
