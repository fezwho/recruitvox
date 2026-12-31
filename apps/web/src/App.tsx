import { lazy, Suspense } from 'react'
import { Link, Route, Routes } from 'react-router'
import Home from './Home'

// The call needs LiveKit's large video library, so only load it on that page.
const InterviewPage = lazy(() => import('./interview/InterviewPage'))

export default function App() {
  return (
    <Suspense fallback={<div className="page-loading" role="status">Loading…</div>}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/interview" element={<InterviewPage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  )
}

function NotFound() {
  return (
    <main className="message">
      <title>Page not found | The Scanner</title>
      <h1>This page doesn't exist</h1>
      <p>The link may be old or mistyped.</p>
      <Link className="button" to="/">
        Go to the home page
      </Link>
    </main>
  )
}
