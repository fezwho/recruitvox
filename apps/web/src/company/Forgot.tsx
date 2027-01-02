import { Link, useActionData, type ActionFunctionArgs } from 'react-router'
import { api } from '../api'
import AccountPage from './AccountPage'
import Field from './Field'
import { attempt } from './session'

export async function action({ request }: ActionFunctionArgs) {
  const { email } = Object.fromEntries(await request.formData())
  return attempt(async () => {
    await api('/password/forgot', 'POST', { email })
    return { asked: String(email) }
  })
}

export function Component() {
  const result = useActionData() as { asked?: string } | undefined
  const back = (
    <p>
      <Link to="/login">Back to log in</Link>
    </p>
  )
  if (result?.asked) {
    return (
      <AccountPage title="Check your email" footer={back}>
        <p>
          If {result.asked} has an account, we sent it a link to choose a new password. The link
          works for 1 hour.
        </p>
      </AccountPage>
    )
  }
  return (
    <AccountPage title="Forgot your password?" button="Email me a link" footer={back}>
      <Field label="Work email" name="email" type="email" autoComplete="username" />
    </AccountPage>
  )
}
