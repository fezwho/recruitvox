import { useEffect, useState } from 'react'

/** Counts down from `total` seconds, and starts again whenever the interviewer corrects it. */
export function useCountdown(total: number | null): number | null {
  const [passed, setPassed] = useState({ total, seconds: 0 })

  useEffect(() => {
    if (total === null) return
    const start = Date.now()
    // Measured from the start time, because browsers slow timers in background tabs.
    const timer = setInterval(
      () => setPassed({ total, seconds: Math.floor((Date.now() - start) / 1000) }),
      250,
    )
    return () => clearInterval(timer)
  }, [total])

  if (total === null) return null
  return passed.total === total ? Math.max(total - passed.seconds, 0) : total
}
