// The deadline also covers authentication and reading the response body.
export async function requestJson(apiFetch, url, { signal, timeout = 20000, ...options } = {}) {
  const controller = new AbortController()
  const cancel = () => controller.abort(signal.reason)
  signal?.addEventListener('abort', cancel, { once: true })
  if (signal?.aborted) cancel()
  const timer = setTimeout(() => controller.abort(new Error('Le serveur ne répond plus. Réessaie dans quelques instants.')), timeout)
  let onAbort
  try {
    return await new Promise((resolve, reject) => {
      onAbort = () => reject(controller.signal.reason)
      controller.signal.addEventListener('abort', onAbort, { once: true })
      if (controller.signal.aborted) return onAbort()
      Promise.resolve().then(async () => {
        const response = await apiFetch(url, { ...options, cache: 'no-store', signal: controller.signal })
        let body
        try { body = await response.json() }
        catch { throw new Error('Réponse du serveur illisible. Recharge la page.') }
        if (!response.ok) throw new Error(body?.error || `Erreur serveur (${response.status})`)
        return body
      }).then(resolve, reject)
    })
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', cancel)
    controller.signal.removeEventListener('abort', onAbort)
  }
}
