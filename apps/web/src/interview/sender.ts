import { api, ApiError } from '../api'

const RETRY_MS = 2000
// How long to keep trying once the call is over.
const PATIENCE_MS = 60_000

/** Sends things during the call, and keeps trying while the connection is down. */
export function createSender(token: string) {
  let giveUpAt = Infinity
  return {
    /** `body` is made again for every try, because it can say how long ago something was. */
    async send<T = void>(path: string, body?: () => unknown): Promise<T> {
      for (;;) {
        try {
          return await api<T>(path, 'POST', body?.(), token)
        } catch (error) {
          const refused = error instanceof ApiError && error.status < 500
          if (refused || Date.now() > giveUpAt) throw error
          await new Promise((resolve) => setTimeout(resolve, RETRY_MS))
        }
      }
    },
    callEnded() {
      giveUpAt = Date.now() + PATIENCE_MS
    },
  }
}
