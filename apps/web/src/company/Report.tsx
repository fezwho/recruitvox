import { useEffect, type ReactNode } from 'react'
import { useFetcher, useRevalidator } from 'react-router'
import { api, type Interview, type Quote } from '../api'
import { IMPORTANCE, outOfFive, PRACTICAL } from './options'
import Steps from '../timeline/Steps'
import { inParts } from './parts'
import Score from './Score'
import { useCanEdit } from './session'

/** The result in short. While the report is being written, it appears here by itself. */
export function Overall({ interview, path }: { interview: Interview; path: string }) {
  const { report, report_state } = interview
  const { revalidate } = useRevalidator()

  useEffect(() => {
    if (report_state !== 'writing') return
    const timer = setInterval(async () => {
      // A failed check is no reason to replace the page with an error. It tries again.
      const now = await api<Interview>(path).catch(() => null)
      if (now && now.report_state !== 'writing') void revalidate()
    }, 3000)
    return () => clearInterval(timer)
  }, [report_state, path, revalidate])

  if (report_state === 'writing') {
    return <p role="status">Writing the report. This takes about half a minute.</p>
  }
  if (report_state === 'missing') return <Missing />
  if (!report) return null
  return (
    <div className="overall">
      <div className="score">
        <p>{report.overall === null ? 'No overall score' : outOfFive(report.overall)}</p>
        {report.overall === null ? null : <Steps score={report.overall} />}
      </div>
      {report.overall === null ? <p>The answers say nothing about what this job needs.</p> : null}
      <p>{report.summary}</p>
      <p className="muted">
        AI wrote this report from the transcript. Check it before you make a decision.
      </p>
    </div>
  )
}

function Missing() {
  const fetcher = useFetcher<{ error: string }>()
  const canEdit = useCanEdit()
  return (
    <div className="next">
      <p>There is no report of this interview yet.</p>
      {canEdit ? (
        <fetcher.Form method="post">
          <button
            className="button"
            name="intent"
            value="report"
            disabled={fetcher.state !== 'idle'}
          >
            Write the report
          </button>
        </fetcher.Form>
      ) : null}
      {fetcher.data ? <p role="alert">{fetcher.data.error}</p> : null}
    </div>
  )
}

type ScoresProps = { report: Interview['report']; timeButton: (at: string) => ReactNode }

const NO_ANSWER = { declined: "Didn't want to say", missing: 'No answer' }

/** Every score with the words behind it, what isn't scored, and the approved questions. */
export function Scores({ report, timeButton }: ScoresProps) {
  if (!report) return null
  const { presentation, details = [] } = report
  const quoted = (quotes: Quote[]) =>
    quotes.length ? (
      <ul className="turns">
        {quotes.map((quote, number) => (
          <li key={number}>
            {timeButton(quote.at)}
            <q>{quote.text}</q>
          </li>
        ))}
      </ul>
    ) : null
  return (
    <>
      <section>
        <h2>Scores</h2>
        <ul className="findings">
          {report.criteria.map(({ text, importance, score, reason, quotes }, index) => (
            <li key={index}>
              <div className="heading">
                <h3>{text}</h3>
                <Score score={score} />
              </div>
              {importance ? <p className="muted">{IMPORTANCE[importance]}</p> : null}
              <p>{reason || "The candidate's own words don't support a score."}</p>
              {quoted(quotes)}
            </li>
          ))}
        </ul>
      </section>
      {presentation ? (
        <section>
          <h2>How they came across</h2>
          <p>{presentation.note}</p>
          {quoted(presentation.quotes)}
          <p className="muted">Based on their words only, and not part of the score.</p>
        </section>
      ) : null}
      {details.length ? (
        <section>
          <h2>Practical details</h2>
          <ul className="findings">
            {details.map(({ text, status, answer, quotes }) => (
              <li key={text}>
                <h3>{PRACTICAL[text] ?? text}</h3>
                {status === 'answered' ? (
                  <p>{answer}</p>
                ) : (
                  <p className="muted">{NO_ANSWER[status]}</p>
                )}
                {quoted(quotes)}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section>
        <h2>Approved questions</h2>
        {inParts(report.questions).map(({ part, items }) => (
          <div key={part} className="part">
            {part ? <h3>{part}</h3> : null}
            <ol className="findings">
              {items.map(({ text, asked, answer }, index) => (
                <li key={index}>
                  {part ? <h4>{text}</h4> : <h3>{text}</h3>}
                  {asked ? <p>{answer}</p> : <p className="muted">Not asked</p>}
                </li>
              ))}
            </ol>
          </div>
        ))}
      </section>
    </>
  )
}
