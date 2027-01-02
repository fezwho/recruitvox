import { Link, redirect, useSearchParams, type ActionFunctionArgs } from 'react-router'
import { api } from '../api'
import AccountPage from './AccountPage'
import Field from './Field'
import { attempt, skipWhenLoggedIn } from './session'

export const loader = skipWhenLoggedIn

export async function action({ request }: ActionFunctionArgs) {
  const { email, password } = Object.fromEntries(await request.formData())
  return attempt(async () => {
    await api('/login', 'POST', { email, password })
    const next = new URL(request.url).searchParams.get('next') ?? ''
    // Only a path on this site. "//evil.example" would lead to another one.
    return redirect(/^\/(?![/\\])/.test(next) ? next : '/jobs')
  })
}

export function Component() {
  const [search] = useSearchParams()
  return (
    <AccountPage
      title="Log in"
      button="Log in"
      footer={
        <div className="account-more">
          <Link to="/forgot">Forgot your password?</Link>
          <p>
            New to RecruitVox? <Link to="/signup">Create a company account</Link>
          </p>
        </div>
      }
    >
      {search.has('changed') ? <p role="status">Your password is changed.</p> : null}
      <Field label="Work email" name="email" type="email" autoComplete="username" />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="current-password"
        maxLength={128}
      />
    </AccountPage>
  )
}
