import type { RouteObject } from 'react-router'
import { COMPANY_ROUTE, logOut } from './company/session'
import ErrorPage from './ErrorPage'
import Home from './Home'
import Root from './Root'

// Pages other than the home page load when they are opened. The call page is the largest,
// because it needs LiveKit's video library.
export const routes: RouteObject[] = [
  {
    Component: Root,
    ErrorBoundary: ErrorPage,
    HydrateFallback: () => (
      <div className="page-loading" role="status">
        Loading…
      </div>
    ),
    children: [
      { path: '/', Component: Home },
      { path: '/interview', lazy: () => import('./interview/InterviewPage') },
      { path: '/login', lazy: () => import('./company/LogIn') },
      { path: '/signup', lazy: () => import('./company/SignUp') },
      { path: '/confirm', lazy: () => import('./company/Confirm') },
      { path: '/forgot', lazy: () => import('./company/Forgot') },
      { path: '/reset', lazy: () => import('./company/Reset') },
      { path: '/join', lazy: () => import('./company/Join') },
      { path: '/logout', action: logOut },
      {
        id: COMPANY_ROUTE,
        lazy: () => import('./company/Company'),
        children: [
          { path: '/jobs', lazy: () => import('./company/Jobs') },
          { path: '/jobs/new', lazy: () => import('./company/JobForm') },
          { path: '/jobs/:jobId', lazy: () => import('./company/JobPage') },
          { path: '/jobs/:jobId/edit', lazy: () => import('./company/JobForm') },
          { path: '/jobs/:jobId/questions', lazy: () => import('./company/JobQuestions') },
          { path: '/jobs/:jobId/candidates/new', lazy: () => import('./company/CandidateForm') },
          {
            path: '/jobs/:jobId/candidates/:candidateId',
            lazy: () => import('./company/CandidatePage'),
          },
          {
            path: '/jobs/:jobId/candidates/:candidateId/interview',
            lazy: () => import('./company/InterviewResult'),
          },
          { path: '/team', lazy: () => import('./company/Team') },
        ],
      },
    ],
  },
]
