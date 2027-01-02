import type { CSSProperties } from 'react'
import './timeline.css'

/** A score out of 5, drawn. The number is always written next to it. */
export default function Steps({ score }: { score: number }) {
  return (
    <span
      className="steps"
      style={{ '--score': `${score * 20}%` } as CSSProperties}
      aria-hidden="true"
    />
  )
}
