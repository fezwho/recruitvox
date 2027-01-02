import {
  Form,
  redirect,
  useActionData,
  useLoaderData,
  useSearchParams,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Delivery, type Me } from '../api'
import AccountPage from './AccountPage'
import Field from './Field'
import { attempt, load } from './session'

type Result = { error?: string; emailed?: Delivery } | undefined

export async function loader({ request }: LoaderFunctionArgs) {
  const me = await load<Me>('/me', request)
  return me.email_confirmed ? redirect('/jobs') : me
}

export async function action({ request }: ActionFunctionArgs) {
  const { code } = Object.fromEntries(await request.formData())
  return attempt(async () => {
    // The button for a new code sends no field.
    if (code === undefined) return api<{ emailed: Delivery }>('/confirm/send', 'POST')
    await api('/confirm', 'POST', { code: String(code).replace(/\s/g, '') })
    return redirect('/jobs')
  })
}

export function Component() {
  const { email } = useLoaderData() as Me
  const [search] = useSearchParams()
  const result = useActionData() as Result
  const emailed = result?.emailed ?? search.get('emailed')
  return (
    <AccountPage
      title="Confirm your email"
      button="Confirm"
      footer={
        <div className="account-more">
          <Form method="post">
            <button className="link">Send a new code</button>
          </Form>
          <Form method="post" action="/logout">
            <button className="link">Use another email</button>
          </Form>
        </div>
      }
    >
      <p role="status">{describe(emailed, email, Boolean(result?.emailed))}</p>
      <Field
        label="Code"
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
        className="code"
        maxLength={12}
        autoFocus
      />
    </AccountPage>
  )
}

function describe(emailed: string | null, email: string, again: boolean): string {
  if (emailed === 'failed') return `We couldn't email ${email}. Send a new code to try again.`
  if (emailed === 'caught') {
    return 'Real email is not set up here. The code is in the test inbox at http://localhost:8025.'
  }
  return `We sent a ${again ? 'new ' : ''}6-digit code to ${email}. It works for 30 minutes.`
}
