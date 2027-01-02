import { redirect, useLoaderData, type ActionFunctionArgs } from 'react-router'
import { api } from '../api'
import AccountPage from './AccountPage'
import { NewPassword } from './Field'
import { attempt } from './session'

export async function loader() {
  // The secret part of the link comes after a #, which browsers never send to a server.
  const token = window.location.hash.slice(1)
  return { token, ...(await api<{ email: string }>('/password/reset/preview', 'POST', { token })) }
}

// The # is gone from the address after submitting, so keep what was loaded with it.
export const shouldRevalidate = () => false

export async function action({ request }: ActionFunctionArgs) {
  const body = Object.fromEntries(await request.formData())
  return attempt(async () => {
    await api('/password/reset', 'POST', body)
    return redirect('/login?changed')
  })
}

export function Component() {
  const { token, email } = useLoaderData<typeof loader>()
  return (
    <AccountPage title="Choose a new password" button="Change password">
      <p>This is for {email}. Every device will be logged out.</p>
      <input type="hidden" name="token" value={token} />
      {/* Lets password managers save the right email with the new password. */}
      <input type="email" value={email} autoComplete="username" readOnly hidden />
      <NewPassword />
    </AccountPage>
  )
}
