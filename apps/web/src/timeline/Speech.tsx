import { clock, type Section, type Spoken } from './times'
import './timeline.css'

type Props = {
  turns: Spoken[]
  sections: Section[]
  /** In seconds. */
  length: number
  /** The answers behind a score. */
  picked?: number[]
  /** With these two it is also the player's slider. */
  now?: number
  onSeek?: (seconds: number) => void
}

/** Who spoke when, as two lanes over the length of the interview. */
export default function Speech({ turns, sections, length, picked, now = 0, onSeek }: Props) {
  return (
    <div className="speech" data-picked={picked !== undefined}>
      <div className="speech-parts" aria-hidden="true">
        {sections.map(({ title, from, to }) => (
          <span
            key={from}
            style={{ left: percent(from / length), width: percent((to - from) / length) }}
          >
            {title}
          </span>
        ))}
      </div>
      <div className="speech-lanes">
        <svg viewBox={`0 0 ${length} 60`} preserveAspectRatio="none" aria-hidden="true">
          {(sections.length ? sections : [{ from: 0, to: length }]).map(({ from, to }, index) => (
            <g key={index} className="track">
              <rect x={from} y="0" width={Math.max(0, to - from - length * 0.002)} height="28" />
              <rect x={from} y="32" width={Math.max(0, to - from - length * 0.002)} height="28" />
            </g>
          ))}
          {turns.map(({ speaker, from, to }, index) => (
            <rect
              key={index}
              className={`${speaker}${picked?.includes(index) ? ' on' : ''}`}
              x={from}
              y={speaker === 'interviewer' ? 0 : 32}
              width={to - from}
              height="28"
            />
          ))}
        </svg>
        {onSeek ? (
          <input
            type="range"
            aria-label="Position in the interview"
            aria-valuetext={clock(now)}
            min={0}
            max={Math.ceil(length)}
            step={1}
            value={Math.round(now)}
            onChange={(event) => onSeek(Number(event.target.value))}
          />
        ) : null}
      </div>
      <div className="speech-times" aria-hidden="true">
        <span>{onSeek ? clock(now) : '0:00'}</span>
        <span className="speech-key">
          <span>
            <i className="interviewer" /> Interviewer
          </span>
          <span>
            <i className="candidate" /> Candidate
          </span>
          {picked ? (
            <span>
              <i /> Behind a score
            </span>
          ) : null}
        </span>
        <span>{clock(length)}</span>
      </div>
    </div>
  )
}

const percent = (share: number) => `${share * 100}%`
