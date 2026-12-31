import { useEffect, useState } from 'react'

/** Counts down from `total` seconds, starting when `total` is first known. */
export function useCountdown(total: number | null): number | null {
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    if (total === null) return
    const start = Date.now()
    // Measured from the start time, because browsers slow timers in background tabs.
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 250)
    return () => clearInterval(timer)
  }, [total])

  return total === null ? null : Math.max(total - elapsed, 0)
}
