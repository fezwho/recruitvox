import { useState } from 'react'
import { CRITERIA, LENGTH, SECTIONS, TURNS } from './example'
import { clock } from './timeline/times'
import Speech from './timeline/Speech'
import Steps from './timeline/Steps'

/** Pick a score to see the words behind it, and when they were said. */
export default function ExampleReport() {
  const [selected, setSelected] = useState(CRITERIA[0])
  const { turn, question, answer, proof, rest } = selected

  return (
    <figure className="example" aria-label="Example report">
      <div className="example-body">
        <div className="example-scores">
          {CRITERIA.map((criterion) => (
            <button
              key={criterion.name}
              aria-pressed={criterion === selected}
              onClick={() => setSelected(criterion)}
            >
              <span>{criterion.name}</span>
              {criterion.score === null ? null : <Steps score={criterion.score} />}
              <span className="value">
                {criterion.score === null ? 'No score' : `${criterion.score} of 5`}
              </span>
            </button>
          ))}
        </div>
        <div className="example-words" role="status">
          {turn === undefined ? (
            <p className="said">
              The candidate never talked about this, so it gets no score instead of a guess.
            </p>
          ) : (
            <>
              <p className="asked">
                <span className="visually-hidden">Interviewer: </span>
                {question}
              </p>
              <p className="said">
                <span className="visually-hidden">Candidate: </span>
                {answer}
                <mark>{proof}</mark>
                {rest}
              </p>
              <p className="muted">At {clock(TURNS[turn].from)} in the interview</p>
            </>
          )}
        </div>
      </div>
      <Speech
        turns={TURNS}
        sections={SECTIONS}
        length={LENGTH}
        picked={turn === undefined ? [] : [turn]}
      />
      <figcaption>An example. Select a score to see the words behind it.</figcaption>
    </figure>
  )
}
