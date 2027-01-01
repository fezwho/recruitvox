import { useEffect, useState } from 'react'
import { useLoaderData } from 'react-router'
import { api, type Invitation } from '../api'
import './Interview.css'
import Interview from './Interview'

export async function loader() {
  // The secret part of the link comes after a #, which browsers never send to a server.
  const token = window.location.hash.slice(1)
  const invitation = token ? await api<Invitation>('/interview', 'GET', undefined, token) : null
  return { token, invitation }
}

export function Component() {
  const { token, invitation } = useLoaderData<typeof loader>()
  // A new key gives every attempt a clean state.
  const [attempt, setAttempt] = useState(1)

  useEffect(() => {
    // Opening another link in the same tab only changes the part after the #.
    const reload = () => window.location.reload()
    window.addEventListener('hashchange', reload)
    return () => window.removeEventListener('hashchange', reload)
  }, [])

  return (
    <div className="interview">
      <title>Interview | RecruitVox</title>
      {invitation ? (
        <Interview
          key={attempt}
          token={token}
          invitation={invitation}
          onRejoin={() => setAttempt(attempt + 1)}
        />
      ) : (
        <main className="message">
          <h1>Open the whole link</h1>
          <p>Part of your interview link is missing. Open it again from the message you got.</p>
        </main>
      )}
    </div>
  )
}
