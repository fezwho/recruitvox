import { Link } from 'react-router'
import ExampleReport from './ExampleReport'
import './Home.css'
import Logo from './Logo'
import ThemeToggle from './ThemeToggle'

export default function Home() {
  return (
    <div className="home">
      <title>Scanner</title>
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
              Scanner interviews your candidates using questions you approve, then shows you what
              they said behind every score.
            </p>
            <div className="actions">
              <Link className="button" to="/signup">
                Create a company account
              </Link>
              <Link className="button quiet" to="/interview">
                Try a 4-minute interview
              </Link>
            </div>
          </div>
        </div>

        <ExampleReport />

        <div className="facts">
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
              Accent, facial expressions and body language. If something looks like cheating, a
              person reviews it, and the score stays the same.
            </p>
          </section>
          <section>
            <h2>What works today</h2>
            <p>
              Company accounts, teams, jobs, CVs, questions drafted by AI and approved by you, and a
              sample interview. Candidate links and reports are being built.
            </p>
          </section>
        </div>
      </main>

      <footer>
        <a href="https://github.com/fezwho/scanner">Source code on GitHub</a>
      </footer>
    </div>
  )
}
