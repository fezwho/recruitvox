import { Outlet, useNavigation } from 'react-router'

/** Around every page. */
export default function Root() {
  const busy = useNavigation().state !== 'idle'
  return (
    <>
      {busy ? <div className="loading-bar" aria-hidden="true" /> : null}
      <Outlet />
    </>
  )
}
