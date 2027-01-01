import { Form, Link, NavLink, Outlet, type LoaderFunctionArgs } from 'react-router'
import type { Me } from '../api'
import Logo from '../Logo'
import ThemeToggle from '../ThemeToggle'
import './company.css'
import { load, useMe } from './session'

export function loader({ request }: LoaderFunctionArgs) {
  return load<Me>('/me', request)
}

/** The frame around every page that needs a login. */
export function Component() {
  const me = useMe()
  return (
    <>
      <header className="company-bar">
        <Link to="/jobs" aria-label="RecruitVox" className="logo">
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
