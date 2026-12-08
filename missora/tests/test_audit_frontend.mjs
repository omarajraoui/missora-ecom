import assert from 'node:assert/strict'
import { clearCvDrafts, setCvDraftOwner } from '../dashboard/src/cvDraftStorage.js'
import { sourceHealthRows } from '../dashboard/src/sourceHealth.js'

globalThis.window = new EventTarget()
globalThis.localStorage = {}
Object.defineProperties(localStorage, {
  getItem: { value: key => localStorage[key] ?? null },
  setItem: { value: (key, value) => { localStorage[key] = String(value) } },
  removeItem: { value: key => { delete localStorage[key] } },
})
let cleared = 0
window.addEventListener('missora-drafts-cleared', () => { cleared++ })
setCvDraftOwner('alice')
localStorage.setItem('missora:cv-layout:v1:alice:', 'private profile')
localStorage.setItem('unrelated', 'kept')
setCvDraftOwner('alice')
assert.equal(localStorage.getItem('missora:cv-layout:v1:alice:'), 'private profile')
setCvDraftOwner('bob')
assert.equal(localStorage.getItem('missora:cv-layout:v1:alice:'), null)
assert.equal(localStorage.getItem('unrelated'), 'kept')
for (const transition of [() => setCvDraftOwner(null), () => clearCvDrafts(), () => {
  localStorage.setItem('missora_workspace', 'new-space'); setCvDraftOwner('bob')
}]) {
  localStorage.setItem('missora:cv-layout:v1:bob:', 'private profile')
  transition()
  assert.equal(localStorage.getItem('missora:cv-layout:v1:bob:'), null)
}
assert.ok(cleared >= 4)
const rows = sourceHealthRows({
  'Free-Work': { status: 'error', fetched: 0, last_success_at: 'yesterday' },
  'Sites entreprises': { status: 'partial', fetched: 12 },
  Remotive: { status: 'ok', fetched: 9 },
}, [{ source: 'freework', carried_over: true }, { source: 'freework' }, { source: 'company', carried_over: true }], 'today')
assert.deepEqual(rows.map(row => row.status), ['En erreur', 'Partielle', 'OK'])
assert.deepEqual(rows.map(row => row.carriedOver), [1, 1, 0])
assert.deepEqual(rows.map(row => row.lastSuccess), ['yesterday', null, 'today'])
assert.deepEqual(rows.map(row => row.fetched), [0, 12, 9])
assert.deepEqual(sourceHealthRows(null), [])
console.log('Brouillons : changement de compte, déconnexion, suppression et espace ; santé des sources : OK.')
