import Steps from '../timeline/Steps'
import { outOfFive } from './options'

/** In a list or next to a heading. Without evidence there is no score. */
export default function Score({ score }: { score: number | null }) {
  if (score === null) return <span className="muted">No score</span>
  return (
    <span className="out-of-five">
      <Steps score={score} />
      <span>{outOfFive(score)}</span>
    </span>
  )
}
