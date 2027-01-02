import { Form, Link, NavLink, Outlet, redirect, type LoaderFunctionArgs } from 'react-router'
import type { Me } from '../api'
import Logo from '../Logo'
import ThemeToggle from '../ThemeToggle'
import './company.css'
import { load, useMe } from './session'

export async function loader({ request }: LoaderFunctionArgs) {
  const me = await load<Me>('/me', request)
  return me.email_confirmed ? me : redirect('/confirm')
}

/** The frame around every page that needs a login. */
export function Component() {
  const me = useMe()
  return (
    <>
      <header className="company-bar">
        <Link to="/jobs" aria-label="RecruitVox">
          <Logo />
        </Link>
        <nav aria-label="Main">
          <NavLink to="/jobs">Jobs</NavLink>
          <NavLink to="/team">Team</NavLink>
        </nav>
        <span className="who">{me.company.name}</span>
        <Form method="post" action="/logout">
          <button className="link">Log out</button>
        </Form>
        <ThemeToggle />
      </header>
      <main className="company">
        <Outlet />
      </main>
    </>
  )
}
