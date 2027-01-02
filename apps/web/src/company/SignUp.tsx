import { Link, redirect, type ActionFunctionArgs } from 'react-router'
import { api, type Delivery } from '../api'
import AccountPage from './AccountPage'
import Field, { NewPassword } from './Field'
import { attempt, skipWhenLoggedIn } from './session'

export const loader = skipWhenLoggedIn

export async function action({ request }: ActionFunctionArgs) {
  const body = Object.fromEntries(await request.formData())
  return attempt(async () => {
    const { emailed } = await api<{ emailed: Delivery }>('/signup', 'POST', body)
    return redirect(emailed === 'sent' ? '/confirm' : `/confirm?emailed=${emailed}`)
  })
}

export function Component() {
  return (
    <AccountPage
      title="Create a company account"
      button="Create account"
      footer={
        <p>
          Already have an account? <Link to="/login">Log in</Link>
        </p>
      }
    >
      <Field label="Company" name="company_name" autoComplete="organization" maxLength={100} />
      <Field label="Your name" name="name" autoComplete="name" maxLength={100} />
      <Field label="Work email" name="email" type="email" autoComplete="username" />
      <NewPassword />
    </AccountPage>
  )
}
