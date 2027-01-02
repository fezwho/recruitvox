import {
  Form,
  Link,
  redirect,
  useActionData,
  useLoaderData,
  useNavigation,
  type ActionFunctionArgs,
  type LoaderFunctionArgs,
} from 'react-router'
import { api, type Candidate, type Job } from '../api'
import Field from './Field'
import PageHead from './PageHead'
import { attempt, load, useCanEdit } from './session'

export function loader({ params, request }: LoaderFunctionArgs) {
  return load<Job>(`/jobs/${params.jobId}`, request)
}

export async function action({ params, request }: ActionFunctionArgs) {
  const form = await request.formData()
  return attempt(async () => {
    const { id } = await api<Candidate>(`/jobs/${params.jobId}/candidates`, 'POST', form)
    return redirect(`/jobs/${params.jobId}/candidates/${id}`)
  })
}

export function Component() {
  const job = useLoaderData<Job>()
  const result = useActionData() as { error: string } | undefined
  const busy = useNavigation().state !== 'idle'
  if (!useCanEdit()) {
    return <p>Viewers can't add candidates. Ask an owner of your team for access.</p>
  }
  return (
    <>
      <title>Add a candidate | RecruitVox</title>
      <PageHead
        title="Add a candidate"
        trail={[
          ['Jobs', '/jobs'],
          [job.title, `/jobs/${job.id}`],
        ]}
      />
      <Form method="post" encType="multipart/form-data" className="form">
        <Field label="Name" name="name" maxLength={100} autoComplete="off" />
        <Field label="Email" name="email" type="email" autoComplete="off" />
        <Field
          label="CV"
          name="cv"
          type="file"
          accept=".pdf,.docx"
          hint="PDF or Word, up to 5 MB. An AI model reads it to draft questions, and its provider doesn't keep it."
        />
        {result ? <p role="alert">{result.error}</p> : null}
        <div className="actions">
          <button className="button" disabled={busy}>
            Add candidate
          </button>
          <Link className="button quiet" to={`/jobs/${job.id}`}>
            Cancel
          </Link>
        </div>
      </Form>
    </>
  )
}
