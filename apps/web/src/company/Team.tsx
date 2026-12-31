import { useState } from 'react'
import {
  useFetcher,
  useLoaderData,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Invite, type Me, type Member, type SentLink } from '../api'
import Field from './Field'
import { day, ROLES } from './options'
import SecretLink from './SecretLink'
import { attempt, load, useMe } from './session'

type TeamData = { members: Member[]; invites: Invite[] }
type Result = { error?: string; link?: string; emailed?: boolean; email?: string } | undefined

export async function loader({ request }: LoaderFunctionArgs): Promise<TeamData> {
  const me = load<Me>('/me', request)
  const members = load<Member[]>('/team', request)
  // Only owners may see invites, so don't ask for them otherwise.
  const invites = me.then(({ role }) =>
    role === 'owner' ? load<Invite[]>('/invites', request) : [],
  )
  const [memberList, inviteList] = await Promise.all([members, invites])
  return { members: memberList, invites: inviteList }
}

export async function action({ request }: ActionFunctionArgs): Promise<Result> {
  const { intent, id, email, role } = Object.fromEntries(await request.formData())
  return attempt(async (): Promise<Result> => {
    if (intent === 'invite') {
      const { token, emailed } = await api<SentLink>('/invites', 'POST', { email, role })
      return { link: `${window.location.origin}/join#${token}`, emailed, email: String(email) }
    }
    if (intent === 'cancel') await api(`/invites/${id}`, 'DELETE')
    if (intent === 'remove') await api(`/team/${id}`, 'DELETE')
    if (intent === 'role') await api(`/team/${id}`, 'PATCH', { role })
    return {}
  })
}

export function Component() {
  const { members, invites } = useLoaderData<TeamData>()
  const me = useMe()
  const isOwner = me.role === 'owner'
  return (
    <>
      <title>Team | Scanner</title>
      <h1>Team</h1>
      <ul className="rows">
        {members.map((member) => (
          <MemberRow key={member.id} member={member} editable={isOwner && member.id !== me.id} />
        ))}
      </ul>
      {isOwner ? <InviteForm /> : null}
      {invites.length > 0 ? (
        <section>
          <h2>Waiting to join</h2>
          <ul className="rows">
            {invites.map((invite) => (
              <InviteRow key={invite.id} invite={invite} />
            ))}
          </ul>
        </section>
      ) : null}
    </>
  )
}

function MemberRow({ member, editable }: { member: Member; editable: boolean }) {
  const fetcher = useFetcher<Result>()
  const [confirming, setConfirming] = useState(false)
  const change = (fields: Record<string, string>) =>
    fetcher.submit({ id: member.id, ...fields }, { method: 'post' })

  return (
    <li>
      <span>
        {member.name}
        <span className="muted email">{member.email}</span>
      </span>
      {!editable ? (
        <span>{ROLES[member.role]}</span>
      ) : confirming ? (
        <span className="actions">
          Remove {member.name}?
          <button className="button" onClick={() => change({ intent: 'remove' })}>
            Remove
          </button>
          <button className="button quiet" onClick={() => setConfirming(false)}>
            Keep
          </button>
        </span>
      ) : (
        <span className="actions">
          <select
            aria-label={`Role of ${member.name}`}
            value={String(fetcher.formData?.get('role') ?? member.role)}
            onChange={(event) => change({ intent: 'role', role: event.target.value })}
          >
            {Object.entries(ROLES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <button
            className="link"
            aria-label={`Remove ${member.name}`}
            onClick={() => setConfirming(true)}
          >
            Remove
          </button>
        </span>
      )}
      {fetcher.data?.error ? <p role="alert">{fetcher.data.error}</p> : null}
    </li>
  )
}

function InviteForm() {
  const fetcher = useFetcher<Result>()
  const link = fetcher.data?.link

  return (
    <section>
      <h2>Invite someone</h2>
      <fetcher.Form method="post" className="invite">
        <input type="hidden" name="intent" value="invite" />
        <Field label="Their work email" name="email" type="email" autoComplete="off" />
        <div className="field">
          <label htmlFor="role">Role</label>
          <select id="role" name="role" defaultValue="recruiter">
            <option value="viewer">Viewer, can read</option>
            <option value="recruiter">Recruiter, can also edit jobs</option>
            <option value="owner">Owner, can also manage the team</option>
          </select>
        </div>
        <button className="button" disabled={fetcher.state !== 'idle'}>
          Email invite
        </button>
      </fetcher.Form>
      {fetcher.data?.error ? <p role="alert">{fetcher.data.error}</p> : null}
      {link ? (
        <SecretLink
          link={link}
          label={`${
            fetcher.data?.emailed
              ? `We emailed this link to ${fetcher.data.email}.`
              : "We couldn't send the email. Copy this link and send it to them yourself."
          } It works once, for 7 days, and we can't show it again.`}
        />
      ) : null}
    </section>
  )
}

function InviteRow({ invite }: { invite: Invite }) {
  const fetcher = useFetcher<Result>()
  return (
    <li>
      <span>
        {invite.email}
        <span className="muted email">
          {ROLES[invite.role]}, until {day(invite.expires_at)}
        </span>
      </span>
      <fetcher.Form method="post">
        <input type="hidden" name="intent" value="cancel" />
        <input type="hidden" name="id" value={invite.id} />
        <button className="link" aria-label={`Cancel invite for ${invite.email}`}>
          Cancel invite
        </button>
      </fetcher.Form>
    </li>
  )
}
