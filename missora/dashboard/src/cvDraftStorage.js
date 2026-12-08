const PREFIX = 'missora:cv-layout:'
const OWNER = 'missora:cv-draft-owner'

export function clearCvDrafts() {
  try {
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith(PREFIX)) localStorage.removeItem(key)
    }
  } catch { /* Storage may be disabled. In-memory drafts are still invalidated. */ }
  window.dispatchEvent(new Event('missora-drafts-cleared'))
}

export function setCvDraftOwner(identity) {
  try {
    const owner = `${identity || 'local'}:${localStorage.getItem('missora_workspace') || ''}`
    if (localStorage.getItem(OWNER) !== owner) clearCvDrafts()
    localStorage.setItem(OWNER, owner)
  } catch { clearCvDrafts() }
}
