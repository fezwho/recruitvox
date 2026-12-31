import { useEffect, useState } from 'react'

type Status = 'checking' | 'online' | 'offline'

const MESSAGES: Record<Status, string> = {
  checking: 'Checking the server…',
  online: 'Server and database are running.',
  offline: 'The server or database is not reachable.',
}

export default function App() {
  const [status, setStatus] = useState<Status>('checking')

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health/ready', { signal: controller.signal })
      .then((response) => setStatus(response.ok ? 'online' : 'offline'))
      .catch(() => {
        if (!controller.signal.aborted) setStatus('offline')
      })
    return () => controller.abort()
  }, [])

  return (
    <main>
      <h1>The Scanner</h1>
      <p>AI video interviews, on your company's terms.</p>
      <p role="status">{MESSAGES[status]}</p>
    </main>
  )
}
