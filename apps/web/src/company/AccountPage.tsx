import type { ReactNode } from 'react'
import { Form, Link, useActionData, useNavigation } from 'react-router'
import { PLANS } from '../example'
import Logo from '../Logo'
import ThemeToggle from '../ThemeToggle'
import Schedule from '../timeline/Schedule'
import './company.css'

type Props = { title: string; button?: string; children: ReactNode; footer?: ReactNode }

/** The shared frame of the pages around logging in. Without a button, it only says something. */
export default function AccountPage({ title, button, children, footer }: Props) {
  const result = useActionData() as { error?: string } | undefined
  const busy = useNavigation().state !== 'idle'
  return (
    <>
      <title>{`${title} | RecruitVox`}</title>
      <header className="company-bar">
        <Link to="/" aria-label="RecruitVox home page">
          <Logo />
        </Link>
        <ThemeToggle />
      </header>
      <main className="account">
        <div className="account-form">
          <h1>{title}</h1>
          {button ? (
            <Form method="post" className="form">
              {children}
              {result?.error ? <p role="alert">{result.error}</p> : null}
              <button className="button" disabled={busy}>
                {button}
              </button>
            </Form>
          ) : (
            children
          )}
          {footer}
        </div>
        <figure className="account-plan">
          <Schedule parts={PLANS[20]} />
          <figcaption>A 20 minute interview for a backend developer</figcaption>
        </figure>
      </main>
    </>
  )
}
