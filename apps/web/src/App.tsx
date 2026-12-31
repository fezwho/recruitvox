import { useState } from 'react'
import Interview from './Interview'

export default function App() {
  // A new key gives every attempt a clean state.
  const [attempt, setAttempt] = useState(1)
  return <Interview key={attempt} onRestart={() => setAttempt(attempt + 1)} />
}
