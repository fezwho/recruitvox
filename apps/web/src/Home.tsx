import { Link } from 'react-router'
import ExampleReport from './ExampleReport'
import './Home.css'
import Logo from './Logo'

const REPO = 'https://github.com/fezwho/the-scanner'

const STEPS = [
  ['Describe the job', 'Choose the skills that matter and how much each one counts.'],
  [
    'Approve the questions',
    'They are drafted from the job and each CV. No link goes out until you approve them.',
  ],
  ['Share a link', 'Candidates join from their browser. They need no account and no download.'],
  ['Read the report', 'See the scores, the quotes and anything worth a second look. You decide.'],
]

const NEVER_SCORED = [
  ['Accent', 'Answers are judged on what was said, never on how it sounded.'],
  ['Faces and body language', 'It does not guess at emotions, nerves or confidence.'],
  ['Looking away', 'Possible cheating is marked for a person to review. It never changes a score.'],
]

export default function Home() {
  return (
    <div className="home">
      <title>The Scanner: AI video interviews you can check</title>
      <header className="band">
        <Logo />
        <nav aria-label="Main">
          <a href="#how">How it works</a>
          <a href="#fairness">Fairness</a>
          <a href={REPO}>GitHub</a>
        </nav>
      </header>

      <main>
        <section className="band hero">
          <div>
            <h1>AI interviews you can check</h1>
            <p>
              The Scanner holds a live video interview using questions your company approved. Then it
              shows the exact words behind every score.
            </p>
            <Link className="button primary" to="/interview">
              Try a live interview
            </Link>
            <p className="hint">Takes a few minutes. You need a camera and a microphone.</p>
          </div>
          <ExampleReport />
        </section>

        <section id="how" className="band">
          <h2>From job post to decision</h2>
          <p className="lead">
            The live interview works today. The company steps around it are being built now.
          </p>
          <ol className="steps">
            {STEPS.map(([title, text]) => (
              <li key={title}>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="fairness" className="fairness">
          <div className="band">
            <h2>What it will never score</h2>
            <dl>
              {NEVER_SCORED.map(([title, text]) => (
                <div key={title}>
                  <dt>{title}</dt>
                  <dd>{text}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="closing">
          <div className="band">
            <h2>Talk to the interviewer</h2>
            <p>
              Answer a few questions out loud. You can interrupt it, just like a real conversation.
            </p>
            <Link className="button primary" to="/interview">
              Try a live interview
            </Link>
          </div>
          <div className="closing-bars" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
        </section>
      </main>

      <footer className="band">
        <Logo />
        <p>Built with LiveKit, FastAPI and React.</p>
        <a href={REPO}>View the code</a>
      </footer>
    </div>
  )
}
