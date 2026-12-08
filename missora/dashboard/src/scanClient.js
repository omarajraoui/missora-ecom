// Bound both HTTP requests and the full scan, including stalled authentication.
import { requestJson } from './apiRequest.js'

export async function runOfferScan(apiFetch, { signal, resume = false, requestTimeout = 20000, scanTimeout = 540000, pollDelay = 2000 } = {}) {
  const controller = new AbortController()
  const abort = () => controller.abort(signal.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const deadline = setTimeout(() => controller.abort(new Error('Le scan prend trop de temps. Les derniers résultats disponibles sont rechargés.')), scanTimeout)

  const request = (url, options = {}) => requestJson(apiFetch, url, {
    ...options, signal: controller.signal, timeout: requestTimeout,
  })

  try {
    if (!resume) {
      const started = await request('/api/scan', { method: 'POST' })
      if (!['started', 'already_running'].includes(started.status)) throw new Error(started.error || 'Le scan n’a pas démarré.')
    }
    while (true) {
      const status = await request('/api/scan/status')
      if (typeof status.running !== 'boolean') throw new Error('État du scan indisponible.')
      if (!status.running) {
        if (status.error) throw new Error(status.error)
        return status.last_result
      }
      await new Promise(resolve => setTimeout(resolve, pollDelay))
    }
  } finally {
    clearTimeout(deadline)
    signal?.removeEventListener('abort', abort)
  }
}
