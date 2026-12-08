# Missora subscription readiness audit — 16 November 2026

Verdict: substantial private MVP; not ready for public paid subscriptions. My subjective paid-service readiness rating is **3/10**. This rates the ability to sell and reliably deliver a subscription, not the amount of engineering already completed.

The customer-facing workflow exists. The commercial system does not, and several operational and data-quality assumptions still fit a personal tool better than a paid service. More visual polish or a checkout button will not resolve those gaps.

## Scope and evidence

Reviewed the current working tree, recent commits, project handoff and plans, backend routes, authentication, generation and compiler paths, model budget ledger, job admission, frontend flows, deployment units, backups documentation, and test coverage. Existing uncommitted work was included and left intact. No application implementation was changed, no services restarted, and no deployment or paid provider calls were initiated.

Verified during this audit:

| Check | Result |
| --- | --- |
| `.venv/bin/python -m unittest discover tests` | **401 passed**, 114 seconds |
| `node tests/test_audit_frontend.mjs` | Passed |
| `node tests/test_cv_editor.mjs` | Passed |
| `npm run build` in dashboard | Passed |
| `npm run lint` in dashboard | **39 errors, 6 warnings** |
| Browser smoke test | Blocked at Chromium launch: sandbox `setsockopt: Operation not permitted` |
| Malformed truth payload, temporary workspace | Accepted with HTTP 200 |
| Preferences supplied as a list, temporary workspace | Accepted with HTTP 200 |
| Unsupported Elixir/Erlang claim against empty evidence | `prose_issues` returned no issues |
| English localization of a new untranslated profile | Raises a missing-reviewed-translation error |

Local configuration has neither Google credentials, session secret, public origin, owner email, Supabase URL, nor `MISSORA_ENV=production`. With that configuration, the API reports authentication disabled and an anonymous request selects `local`. This was reproduced with temporary configuration, without accessing personal records. It is **not proof of the current public server configuration**: live services could not be inspected through systemd in this sandbox.

Real Google sign-in, live AI output quality, payment processing, production traffic, physical phones/Safari, and a deployed disaster recovery exercise were not verified. Passing mocked tests does not establish those outcomes.

## What is already substantial

- A coherent application journey: CV import and correction, search preferences, offer feed, fit explanations, application messages, document preparation, PDF downloads, application tracking and follow-ups.
- Search and qualification machinery covering contract, location, experience, stack, deduplication, source health, link resolution and retained results when sources fail.
- Generic-profile support exists alongside the owner's tailored workflow. The product is no longer exclusively a hardcoded personal dashboard.
- Google OIDC implementation includes state, nonce, PKCE, signature checking, secure cookies, revocable sessions and CSRF protection. Production startup has a fail-closed guard when explicitly configured as production.
- Tenant-scoped paths and isolation regression tests; account export/deletion and local draft cleanup.
- A generation pipeline that selects approved achievements, performs partial prose/PDF checks, and falls back to profile-based documents.
- Actual cost reservations and tenant-aware model budgets; bounded interactive admission and restricted LaTeX compilation.
- Encrypted backup and restore-check tooling, with tests. This is useful groundwork, although operation of the backup system still needs evidence.

These strengths should be preserved. A wholesale rewrite is not justified by this audit.

## Findings, ordered by launch importance

### 1. No subscription system exists — launch blocker

No implementation was found for checkout, billing customers, paid plans, subscription lifecycle, signed payment webhooks, invoices, cancellation, payment failures, refunds, or paid feature entitlements. The `subscription` variable in `Auth.jsx` is an authentication event listener, not billing.

Model cost caps are not customer entitlements. A paid customer needs a defined allowance and renewal date, reliable access after payment, and consistent access rules after cancellation or payment failure.

### 2. Authentication is implemented but locally unactivated — launch blocker

Evidence: `server.py:101–158`, `src/google_auth.py:31–46`, local configuration presence check.

Without configured auth and without production mode, anonymous requests default to the owner's local workspace; `X-Workspace` can select a separate development workspace. These headers are not authentication. The existing production guard is valuable, but the checked-in service does not itself set production mode.

Before public onboarding: require production configuration at deployment, activate Google against the stable HTTPS domain, explicitly configure the owner role, and exercise real login/logout, expiration, deletion and isolation. Keep development workspace selection inaccessible in production.

### 3. Background work is not durable or coordinated across processes — launch blocker

Evidence: `server.py:193–210`, `277–333`, `672–740`, `src/generation_queue.py`, `src/auto_cv.py`.

- One global scan lock means one user scanning can make another receive HTTP 409; there is no durable scan queue.
- Batch generation has another global lock, runs in a daemon thread, and has no explicit item-count cap.
- Scan/batch status and interactive queue state live in process memory. Restarting cannot reliably resume work or report its persisted outcome.
- Interactive admission does not encompass batch and automatic generation. They can compete for resources outside that admission mechanism.
- Multiple API workers would each have separate queues, states and locks. Simply adding workers would change the limits and reliability assumptions.

Use persisted job records, bounded workers, per-user fairness, retry rules, timeouts, idempotency and restart recovery. Apply admission and entitlements across interactive, batch and automatic work. A successful reconnect should retrieve the same job/result rather than create a second chargeable operation.

### 4. Malformed data is accepted and important writes are non-atomic — launch blocker

Evidence: `server.py:1166–1180`, `1292–1396`, `1423–1434`.

Reproduced: `PUT /api/profile/truth` accepts `{"profile": {}, "experiences": "invalid-string"}`; preferences accept `["invalid-list"]`. Both return 200. Downstream code expects substantially richer, correctly typed structures.

Several routes write directly to JSON files, while some newer document writes already use atomic replacement. Profile creation derives the storage ID from the display name and writes without a collision check; reusing a name can overwrite a saved profile.

Define server-side schemas, bounded values and list lengths, clear 4xx errors, stable unique profile IDs, collision handling, atomic writes, and consistent conflict protection. Subscription and usage mutations must be transactional.

### 5. New customers do not yet receive the owner's complete document experience — paid-value blocker

Evidence: `src/profile_language.py:52`, `src/document_quality.py:18–53`, `src/local_llm.py:162`, onboarding and profile UI.

English generation requires reviewed translations stored in the profile, including translations of each experience. New CV import does not populate those translations, and no translation-review UI was found. Automatically detecting an English offer can therefore lead a new user into a failing generation path.

The prose checker uses a fixed technology list. The reproduced unsupported Elixir/Erlang sentence passed. Approved achievements receive stronger protection, but checks do not establish the truth of arbitrary generated claims or relationships between facts. Do not market this as a guarantee that the model never invents anything.

Add a customer translation/review journey or clearly gate English before starting a job. Evaluate generation across unrelated profiles, short CVs, career changes and both languages. Make fallback versus AI-generated output explicit, and specify how it affects the customer's allowance.

### 6. The delivery setup remains a development setup — launch blocker

Evidence: `deploy/itkeys-api.service`, `deploy/itkeys-web.service`, `server.py:2319`.

The checked-in API service starts Flask's built-in server; the frontend service runs `npm run dev`. Flask explicitly advises using a production server for deployment: <https://flask.palletsprojects.com/en/stable/tutorial/deploy/>.

Serve compiled frontend assets and use a production API server, with a stable HTTPS origin, deployment checks and rollback. Coordinate background state before increasing API process count. Basic logs exist, but no application health/readiness endpoints, error reporting integration, operational alerting, or CI workflow were found in the repository.

### 7. The cost model can deny service to all subscribers — launch blocker

Evidence: `src/llm_budget.py:66–80,112–145` and local configuration.

The configured global model budget is $5/month; the default individual workspace budget is $2/month. These are internal spend limits, independent of plan or subscription renewal. Once aggregate spending reaches the global cap, model calls are refused for everyone, including otherwise eligible paying users. Fallback documents may still be produced.

Keep a global emergency cap, but size it deliberately, alert before exhaustion, and distinguish supplier cost from customer allowance. Include regeneration, validation retries, translations, automatic documents, infrastructure and support when measuring cost. Repository model-price tables and README cost estimates need separate verification before any profitability claim.

### 8. Offer coverage and match quality need a measurable product promise

Saved scan: **15 November, 251 raw stored offers**, with five sources contributing offers. France Travail reports unavailable API access. All stored offers have descriptions and application URLs; **239 resolution states are resolved and 12 blocked**. These are stored states, not fresh checks of current availability.

The raw snapshot includes 26 excluded offers; the API subsequently requalifies and filters, so 251 is not the final visible count. Fifty offers have stored age above 30 days; some old company listings are intentionally retained, so age alone does not establish expiration. Rate bounds are present on 86 offers; absence of a rate should remain explicit.

The planned separate accessibility, attractiveness and confidence measures are not present as separate scores in this snapshot. More fundamentally, a fit score is not a validated probability of getting hired. Establish an annotated sample across target customer types and measure useful matches, duplicate/stale links and first-session value. Restrict launch claims to sources and professions actually validated.

### 9. Operational and customer support gaps remain

- Backup scripts exist, but scheduled successful off-machine backups and a production restore were not established. The documentation says scheduling must be installed separately.
- Generated output is excluded from the documented backups. Decide whether exports are reproducible or must be restored; preserve the corresponding source facts, templates and generation version.
- No customer billing/support workflow, billing audit trail, or privacy/terms pages were found in the application source. Establish published policies and obtain the appropriate review before selling; this audit is not a legal assessment.
- Account deletion needs a defined interaction with active subscriptions, billing records, backups and retention. Deleting app files must not leave a customer being charged unknowingly.
- There are no measured uptime, capacity, job latency, generation-success or support targets. Existing logs and unit tests do not provide these measurements.
- Daily alerts and automatic inbox tracking are not a verified customer capability; the handoff describes email ingestion via an external session connector/manual import.

### 10. Engineering quality gates need repair

Lint currently fails with 39 errors and 6 warnings, including hook/ref rules, empty catches and unused code. Some are tooling/style rules rather than proven runtime defects; still, the project's declared gate is red.

`server.py` has 2,319 lines; `App.jsx` has 3,210. Split by responsibility as subscription work is introduced, particularly auth, billing, profiles, jobs and document flows. No rewrite or microservices are required. Several frontend requests swallow failures; critical saves and tracking failures must be visible and recoverable.

README claims such as “no tests” and parts of the handoff no longer reflect the code. Uncommitted tracked changes and two untracked inputs were present at audit start. Establish a reviewed, reproducible release commit before treating local behavior as deployed behavior.

## Minimum subscription design

Recommendation: start with a limited free experience and **one paid monthly plan** with an explicit document allowance. Treat plan names, prices and allowance sizes as hypotheses until actual usage and customer feedback support them. Avoid an unlimited-generation promise at launch.

Keep Flask and React. Introduce a transactional commercial data model, preferably in managed PostgreSQL, for accounts, billing customer IDs, subscriptions, plan versions, entitlement periods, usage reservations, processed billing events, and jobs. SQLite can support a constrained single-instance beta; changing databases alone would not fix the current job lifecycle.

Required behavior:

1. The server selects approved price IDs and associates checkout with the authenticated account. The browser cannot choose an entitlement or another user's billing identity.
2. Signed webhooks update persisted subscription state. Handle duplicate delivery, retries and events arriving out of order; reconcile with provider state when needed. A checkout success redirect alone never grants access.
3. Subscription periods control customer allowance renewal. Calendar-month supplier budgets remain separate.
4. Before work, atomically reserve a customer credit. Complete it once when the promised usable output is delivered. Release it on qualifying failure. Preserve supplier cost accounting even if a customer credit is returned.
5. An idempotency key binds a retry to the same job and usage entry. Cover interactive, batch, automatic generation and any paid refinements.
6. Customers can see plan, allowance, renewal/cancellation date, payment state and invoices, and can update payment details or cancel. Preserve access through the paid period according to the published policy.
7. Define trial expiry, failed renewal and grace periods, downgrade, refund, deletion and reactivation behavior. Cancellation and deletion are separate operations with a clear relationship.
8. Keep billing events, administrative corrections and entitlement changes auditable. A reconciliation task detects paid-but-blocked and unpaid-but-enabled accounts.

Stripe's primary documentation confirms asynchronous subscription handling, signed events and event-delivery considerations: <https://docs.stripe.com/billing/subscriptions/webhooks> and <https://docs.stripe.com/webhooks>. Its hosted customer portal covers payment methods, invoices and subscription management: <https://docs.stripe.com/customer-management>.

## Delivery order and release gates

| Stage | Deliverable | Gate |
| --- | --- | --- |
| 1. Stabilize customer workflows | Auth configured, schemas, safe saves/profile IDs, new-user English handling, lint repaired | Real login and two-account isolation pass; malformed writes fail safely; clean import-to-download journey works |
| 2. Make work reliable | Durable jobs, shared admission, bounded workloads, restart/reconnect behavior | Restart during scan/generation recovers to a known state; concurrent tenants cannot exceed limits or duplicate output |
| 3. Add subscriptions | Hosted checkout/portal, webhook processing, transactional usage and billing views | Sandbox lifecycle tests pass: renewal, failure, cancellation, duplicate/out-of-order events, retries, refunds and deletion policy |
| 4. Operate it | Production serving, stable domain, CI, health/error/cost alerts, backups and recovery | Repeatable release/rollback; off-machine restore demonstrated; capacity and job latency measured |
| 5. Prove paid value | Small supervised beta using real target customers | Track activation, useful offers, document quality, generation failure, cost per active user, support demand and repeat use before widening access |

Start with roughly 5–10 supervised beta users; that is a suggested learning cohort, not a supported-capacity claim. For paid launch, require successful real end-to-end journeys and billing sandbox tests, a demonstrated restore, measured concurrency, and visible handling of failures. Agree numeric quality/latency targets before the pilot and evaluate against them rather than retrospectively declaring success.

The commercial risk is not only compute cost: job seekers may leave when hired or when they do not see useful opportunities. Treat that as a product hypothesis to test. Measure recurring value before expanding plans or making annual commitments.

**Recommended next work:** stabilize the first-time customer journey and durable jobs, then implement one complete subscription lifecycle. Further cosmetic work and additional sources should not outrank those launch blockers.
