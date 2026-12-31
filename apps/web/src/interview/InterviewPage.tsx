import { useState } from 'react'
import './Interview.css'
import Interview from './Interview'

export default function InterviewPage() {
  // A new key gives every attempt a clean state.
  const [attempt, setAttempt] = useState(1)
  return (
    <div className="interview">
      <title>Interview | The Scanner</title>
      <Interview key={attempt} onRestart={() => setAttempt(attempt + 1)} />
    </div>
  )
}
