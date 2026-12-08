import { clearCvDrafts, setCvDraftOwner } from './cvDraftStorage'
import { supabase } from './supabase'

let auth = { enabled: false, user: null, csrf: null }
export function authEnabled() { return auth.enabled }
export async function loadAuth() {
  const response = await fetch('/api/auth/session', { credentials: 'same-origin', cache: 'no-store' })
  if (!response.ok) throw new Error('Connexion indisponible. Réessaie.')
  auth = await response.json()
  if (auth.enabled) setCvDraftOwner(auth.user?.id)
  return auth
}
export function currentWorkspace() {
  try { return localStorage.getItem('missora_workspace') || '' } catch { return '' }
}
export async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers)
  if (auth.enabled) {
    if (!['GET', 'HEAD', 'OPTIONS'].includes((options.method || 'GET').toUpperCase()) && auth.csrf) headers.set('X-CSRF-Token', auth.csrf)
  } else {
    const { data: { session } } = await supabase.auth.getSession()
    if (session?.access_token) headers.set('Authorization', `Bearer ${session.access_token}`)
    if (currentWorkspace()) headers.set('X-Workspace', currentWorkspace())
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(url, { ...options, credentials: 'same-origin', headers })
  if (auth.enabled && response.status === 401) window.dispatchEvent(new Event('missora-session-expired'))
  if (response.ok && url === '/api/account' && (options.method || '').toUpperCase() === 'DELETE') clearCvDrafts()
  return response
}
