import { useState } from 'react'
import { Link } from 'react-router'
import { PLANS } from './example'
import ExampleReport from './ExampleReport'
import './Home.css'
import LengthPicker from './LengthPicker'
import Logo from './Logo'
import ThemeToggle from './ThemeToggle'
import Progress from './timeline/Progress'
import Schedule from './timeline/Schedule'

export default function Home() {
  return (
    <div className="home">
      <title>RecruitVox</title>
      <header>
        <Logo />
        <nav aria-label="Account">
          <Link to="/login">Log in</Link>
          <ThemeToggle />
        </nav>
      </header>

      <main>
        <div className="intro">
          <h1>Video interviews, held by AI</h1>
          <div>
            <p>
              RecruitVox interviews your candidates using questions you approve, then shows you what
              they said behind every score.
            </p>
            <Link className="button large" to="/signup">
              Create a company account
            </Link>
          </div>
        </div>

        <ExampleReport />
        <ExamplePlan />

        <section className="split">
          <div className="split-text">
            <h2>It follows up like an interviewer</h2>
            <p>
              It asks about what the candidate just said, moves on when an answer is complete, and
              cuts in when one drifts off.
            </p>
          </div>
          <div className="example-call" role="img" aria-label="Example of a follow-up question">
            <Progress parts={PLANS[20]} current="Reliability" />
            <div className="example-voice">
              <span />
              <span />
              <span />
            </div>
            <p>You said the totals matched. What would you have done if they hadn't?</p>
          </div>
        </section>

        <section className="split">
          <div className="split-text">
            <h2>What isn't scored</h2>
          </div>
          <p className="unscored">
            Accent, facial expressions and body language. If something looks like cheating, a person
            reviews it, and the score stays the same.
          </p>
        </section>
      </main>

      <footer>
        <Logo />
        <nav aria-label="More">
          <Link to="/signup">Create a company account</Link>
          <a href="https://github.com/fezwho/recruitvox">Source code on GitHub</a>
        </nav>
      </footer>
    </div>
  )
}

function ExamplePlan() {
  const [length, setLength] = useState<keyof typeof PLANS>(20)
  return (
    <section className="split">
      <div className="split-text">
        <h2>You approve the plan</h2>
        <p>
          Pick a length. RecruitVox drafts topics and questions from the job and the CV, and asks
          nothing until you approve it.
        </p>
        <LengthPicker
          legend="Minutes"
          name="length"
          lengths={Object.keys(PLANS).map(Number)}
          defaultValue={length}
          onPick={(minutes) => setLength(minutes as keyof typeof PLANS)}
        />
      </div>
      <Schedule parts={PLANS[length]} />
    </section>
  )
}
