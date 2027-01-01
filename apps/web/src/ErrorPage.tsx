import { isRouteErrorResponse, Link, useRouteError } from 'react-router'
import { ApiError } from './api'

export default function ErrorPage() {
  const error = useRouteError()
  const missing =
    (isRouteErrorResponse(error) || error instanceof ApiError) &&
    (error.status === 404 || error.status === 422)
  const [title, explanation] =
    error instanceof ApiError
      ? ["This page isn't available", error.message]
      : ["This page doesn't exist", 'The link may be old or mistyped.']
  return (
    <main className="message">
      <title>{`${missing ? 'Page not found' : 'Something went wrong'} | RecruitVox`}</title>
      <h1>{missing ? title : 'Something went wrong'}</h1>
      <p>{missing ? explanation : 'Please reload the page to try again.'}</p>
      <Link className="button" to="/">
        Go to the home page
      </Link>
    </main>
  )
}
