import { useState } from 'react'

const TRANSCRIPT = [
  {
    speaker: 'Interviewer',
    parts: ['Tell me about something you built that broke in production.'],
  },
  {
    speaker: 'Candidate',
    parts: [
      'Our payments service charged some customers twice. ',
      { id: 'owns', text: 'I owned the fix.' },
      ' ',
      {
        id: 'cause',
        text: 'I gave every payment a unique key, so a retry could never charge again.',
      },
    ],
  },
  { speaker: 'Interviewer', parts: ['How did you know it worked?'] },
  {
    speaker: 'Candidate',
    parts: [
      { id: 'checks', text: 'We replayed a day of traffic and compared the totals.' },
      ' They matched.',
    ],
  },
]

const CRITERIA = [
  { id: 'cause', name: 'Finds the root cause', score: 5 },
  { id: 'owns', name: 'Takes ownership', score: 4 },
  { id: 'checks', name: 'Checks the result', score: 4 },
  { id: 'weighs', name: 'Weighs alternatives', score: null },
]

/** Pick a score to see the words behind it. */
export default function ExampleReport() {
  const [selected, setSelected] = useState('cause')
  const noEvidence = CRITERIA.find(({ id }) => id === selected)?.score === null

  return (
    <figure className="report">
      <figcaption>Example report. Select a score to see the words behind it.</figcaption>
      <div className="report-body">
        <div className="report-scores">
          {CRITERIA.map(({ id, name, score }) => (
            <button key={id} aria-pressed={id === selected} onClick={() => setSelected(id)}>
              <span>{name}</span>
              <span>{score === null ? 'No score' : `${score} of 5`}</span>
            </button>
          ))}
          <p role="status">
            {noEvidence
              ? 'The candidate never talked about this, so it gets no score instead of a guess.'
              : 'The underlined words are why this score was given.'}
          </p>
        </div>
        <div className="report-quotes">
          {TRANSCRIPT.map(({ speaker, parts }, line) => (
            <p key={line} className={speaker === 'Candidate' ? 'said' : 'asked'}>
              <span className="visually-hidden">{speaker}: </span>
              {parts.map((part) =>
                typeof part === 'string' ? (
                  part
                ) : part.id === selected ? (
                  <mark key={part.id}>{part.text}</mark>
                ) : (
                  <span key={part.id}>{part.text}</span>
                ),
              )}
            </p>
          ))}
        </div>
      </div>
    </figure>
  )
}
