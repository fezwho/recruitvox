import { Link } from 'react-router'
import ExampleReport from './ExampleReport'
import './Home.css'
import Logo from './Logo'

const REPO = 'https://github.com/fezwho/scanner'

export default function Home() {
  return (
    <div className="home">
      <title>Scanner</title>
      <header>
        <Logo />
        <a href={REPO}>GitHub</a>
      </header>

      <main>
        <h1>Video interviews, held by AI</h1>
        <p>
          Scanner interviews your candidates using questions you approve, then shows you what they
          said behind every score.
        </p>
        <div className="start">
          <Link className="button" to="/interview">
            Try a live interview
          </Link>
          <span className="muted">4 minutes, with camera and microphone</span>
        </div>

        <ExampleReport />

        <section>
          <h2>How it works</h2>
          <ol>
            <li>Add the job, what you are looking for, and each candidate's CV.</li>
            <li>Check the questions. Nothing is sent until you approve them.</li>
            <li>Send each candidate a link. They join from their browser.</li>
            <li>Read the report and decide.</li>
          </ol>
        </section>

        <section>
          <h2>What isn't scored</h2>
          <p>
            Accent, facial expressions and body language. If something looks like cheating, a person
            reviews it, and the score stays the same.
          </p>
        </section>

        <section>
          <h2>Status</h2>
          <p>In development. The live interview works today, and the company side comes next.</p>
        </section>
      </main>
    </div>
  )
}
