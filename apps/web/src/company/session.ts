import { redirect, useRouteLoaderData } from 'react-router'
import { api, ApiError, type Me } from '../api'

export const COMPANY_ROUTE = 'company'

/** For pages that need a login: sends people to the login page and brings them back after. */
export async function load<T>(path: string, request: Request): Promise<T> {
  try {
    return await api<T>(path)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      const { pathname } = new URL(request.url)
      throw redirect(`/login?next=${encodeURIComponent(pathname)}`)
    }
    throw error
  }
}

/** For login and sign-up: people who are already logged in don't need them. */
export async function skipWhenLoggedIn() {
  const me = await api<Me>('/me').catch(() => null)
  return me ? redirect('/jobs') : null
}

export async function logOut() {
  await api('/logout', 'POST')
  return redirect('/')
}

/** Run a change, and give the form a message to show if it is refused. */
export async function attempt<T>(change: () => Promise<T>) {
  try {
    return await change()
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message }
    // A browser throws TypeError when the server can't be reached.
    if (error instanceof TypeError) return { error: "We can't reach RecruitVox. Please try again." }
    throw error
  }
}

/** The person who is logged in. */
export function useMe(): Me {
  return useRouteLoaderData(COMPANY_ROUTE) as Me
}

export function useCanEdit(): boolean {
  return useMe().role !== 'viewer'
}
