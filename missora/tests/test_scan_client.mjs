import assert from 'node:assert/strict'
import { runOfferScan } from '../dashboard/src/scanClient.js'
import { requestJson } from '../dashboard/src/apiRequest.js'

const response = (body, status = 200) => ({ ok: status < 400, status, json: async () => body })
const fast = { pollDelay: 0, requestTimeout: 30, scanTimeout: 300 }
for (const start of ['started', 'already_running']) {
  const calls = []
  const replies = [response({ status: start }), response({ running: true }), response({ running: false, last_result: { total: 210, new: 3 } })]
  const result = await runOfferScan(async (url, options) => {
    calls.push(url)
    assert.equal(options.cache, 'no-store')
    return replies.shift()
  }, fast)
  assert.equal(result.total, 210)
  assert.deepEqual(calls, ['/api/scan', '/api/scan/status', '/api/scan/status'])
}
let calls = 0
await assert.rejects(runOfferScan(async () => { calls++; return response({ error: 'Service occupé' }, 409) }, fast), /Service occupé/)
assert.equal(calls, 1, 'A failed start must not poll another scan')
for (const status of [{ running: false, error: 'Le scan a échoué' }, { unexpected: true }]) {
  await assert.rejects(runOfferScan(async url => response(url === '/api/scan' ? { status: 'started' } : status), fast), /échoué|indisponible/)
}
const resumedCalls = []
const resumed = await runOfferScan(async url => {
  resumedCalls.push(url)
  return response({ running: false, last_result: { total: 207 } })
}, { ...fast, resume: true })
assert.equal(resumed.total, 207)
assert.deepEqual(resumedCalls, ['/api/scan/status'], 'Reloading must monitor the existing scan without starting another')
for (const stalledAt of ['/api/scan', '/api/scan/status']) {
  await assert.rejects(runOfferScan(async url => url === stalledAt ? new Promise(() => {}) : response({ status: 'started' }), fast), /ne répond plus/)
}
await assert.rejects(runOfferScan(async url => url === '/api/scan' ? response({ status: 'started' }) : { ok: true, json: () => new Promise(() => {}) }, fast), /ne répond plus/)
await assert.rejects(runOfferScan(async url => response(url === '/api/scan' ? { status: 'started' } : { running: true }), { ...fast, scanTimeout: 15 }), /trop de temps/)
const controller = new AbortController()
controller.abort(new Error('unmounted'))
await assert.rejects(runOfferScan(async () => { throw new Error('Must not fetch') }, { ...fast, signal: controller.signal }), /unmounted/)
await assert.rejects(requestJson(async () => new Promise(() => {}), '/api/offers', { timeout: 10 }), /ne répond plus/)
await assert.rejects(requestJson(async () => ({ ok: true, json: async () => { throw new Error('HTML page') } }), '/api/offers'), /illisible/)
console.log('Scan: success, busy server, failure, invalid response, stalled request/body, total deadline and cancellation: OK')
