import { redirect, useLoaderData, type ActionFunctionArgs } from 'react-router'
import { api, type Role } from '../api'
import AccountPage from './AccountPage'
import Field, { NewPassword } from './Field'
import { attempt } from './session'

type Preview = { company_name: string; email: string; role: Role }

export async function loader() {
  // The secret part of the link comes after a #, which browsers never send to a server.
  const token = window.location.hash.slice(1)
  return { token, ...(await api<Preview>('/join/preview', 'POST', { token })) }
}

// The # is gone from the address after submitting, so keep what was loaded with it.
export const shouldRevalidate = () => false

export async function action({ request }: ActionFunctionArgs) {
  const body = Object.fromEntries(await request.formData())
  return attempt(async () => {
    await api('/join', 'POST', body)
    return redirect('/jobs')
  })
}

export function Component() {
  const { token, company_name, email, role } = useLoaderData<typeof loader>()
  return (
    <AccountPage title={`Join ${company_name}`} button="Join">
      <p>
        You were invited as {role === 'owner' ? 'an' : 'a'} {role}. You will log in with {email}.
      </p>
      <input type="hidden" name="token" value={token} />
      {/* Lets password managers save the right email with the new password. */}
      <input type="email" value={email} autoComplete="username" readOnly hidden />
      <Field label="Your name" name="name" autoComplete="name" maxLength={100} />
      <NewPassword />
    </AccountPage>
  )
}
