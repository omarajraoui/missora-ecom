# Missora — finish for Omar, then sell

Status: delivery baseline proposed on 16 November 2026. The first scan-reliability increment was implemented on 25 November; backend activation and live acceptance remain pending.

## Engineering review and first reliability increment — 25 November 2026

Priority confirmed by Omar: reliable scans, offers and applications. Keep the Flask/React application and deliver small, verifiable changes on the current branch.

Repository inventory: 199 tracked files, including 88 Python files. Architecture review covered source ingestion, qualification/ranking, API/authentication and workspace paths, document generation/compilation, application tracking, frontend request handling, deployment and backup tooling. Generated output, dependencies, credentials and private user datasets are not reviewable source code. This is an architecture and critical-path review, not a claim that every line has received a security audit.

Verified starting evidence: 401 Python tests pass; frontend lint has 39 errors and 6 warnings. Existing owner-workflow edits were preserved. Browser execution and live service checks remain blocked by this session's sandbox, so local verification must not be described as a live acceptance test.

Implemented in the first increment:

- Persist each workspace's latest scan state in a private `.scan_state.json`, written atomically. Keep the job identifier, kind, start/end times, outcome, user-readable error and result.
- When a new API process reads a previously running job, report an interruption. Do not claim to resume its worker. Previous complete offer files remain readable.
- Share lifecycle handling between normal and technician scans. Check subprocess exit status, bound runtime, release the scan slot after startup/worker failures, and reject false success when no new result file was written.
- Keep another workspace's preferences out of the owner's scanner environment. Scan state is excluded from account exports through the existing hidden-file rule and is ignored by Git.
- On page reload, monitor an existing scan without starting another. Bound requests including authentication and JSON body reading; surface failures and reload available results after scan monitoring ends.
- Label the completion count as collected offers **before filtering**. This count must not be compared directly with the qualified/filtered list in the dashboard.

Validation: 414 Python tests pass after the changes, including 13 new scan-state/API cases. The three JavaScript checks pass (scan requests/recovery, existing frontend regression checks, CV editor calculations), and the frontend production build passes. The scan client tests cover blocked start/status/body reads, failed starts, failed jobs, the total deadline, cancellation and monitoring an existing scan without issuing a new POST. Final lint still fails with 39 errors and 5 warnings; the two request/scan modules pass lint. Mobile/desktop browser acceptance is still pending because Chromium cannot start in this sandbox.

Deployment status: frontend build regenerated; the backend needs an API restart after checking that no scan is active. The running services cannot be inspected or restarted from this session. Do not restart `itkeys-tunnel` or change its address. The state store supports the existing **single API process** deployment; it is not a distributed queue. Generation and batch jobs are still not durable.

Next reliability work, in delivery order:

1. Distinguish a new scan from a new source fetch. Free-Work/Remotive cache for six hours and Himalayas for 24 hours, so another scan may correctly reuse the same inventory. Display actual source freshness and degraded coverage without bypassing source limits.
2. Verify expiry, carry-over and final application destinations on a reviewed sample. Check all-source failure explicitly rather than treating a finished collector as sufficient evidence of a useful refresh.
3. Make generation retries idempotent and recoverable. `add_application` currently inserts a new row unless replacement is requested; a lost response can therefore lead to duplicate cards when retried.
4. Validate profile/preference payloads, make remaining saves atomic and prevent profile-name collisions. The targeted text editor already uses atomic writes and revision checks; the other profile routes do not consistently do so.
5. Repair the existing lint gate, split the large API/frontend modules by responsibility, and add reproducible release checks. Preserve owner ranking rules and verified CV facts throughout.

The 207 offers reported by the user were not reproduced against the live deployment. The local snapshot's qualification count does not establish what the running API or browser received. This discrepancy remains an explicit live-check item.

## Direction and scope

Deliver three releases in order:

1. **Personal release:** Omar uses Missora daily to find suitable work, prepare truthful applications and track real submissions without developer intervention.
2. **Customer beta:** people across different professions receive useful inventory and an adaptive, fast onboarding experience, with protected accounts and reliable jobs.
3. **Paid release:** a defined subscription is sold, delivered, monitored and supported reliably.

The public product is intended for multiple professions. The first release focuses on Omar because that is the first user's immediate need, not because the commercial product is being narrowed to tech. Build shared capabilities where practical; preserve Omar's existing verified profile and search rules.

“Finished” means meeting a release's acceptance conditions, not implementing every idea in the old plans. An interview or a job offer is a desired outcome, not a software acceptance criterion we can guarantee.

This plan sets delivery order. `MATCHING_ONBOARDING_PLAN.md` provides the broad matching/onboarding design. `SUBSCRIPTION_READINESS_AUDIT.md` records the technical findings. Older handoffs are historical evidence rather than a current backlog.

## Starting evidence

The audit ran 401 passing Python tests, two passing JavaScript scripts and a passing frontend build. Lint reports 39 errors and 6 warnings. Current browser execution is blocked by sandbox restrictions; visual/device checks must still be performed in a working environment.

Uncommitted owner-workflow changes already exist, including language selection, regeneration and document layout work. Review and preserve these before building further. Passing local tests is not evidence of production deployment, live source coverage or real AI output quality.

The largest future commercial blocker is inventory: non-software searches currently use only Remotive by default. Company sources and France Travail are restricted to software profiles; legacy generalist sources are disabled locally. Do not confuse generic matching fixtures with proven real-world coverage.

## Release 1 — dependable personal tool

### Phase 0: establish a reproducible baseline

| ID | Work | Done when |
| --- | --- | --- |
| P0-1 | Review existing uncommitted changes and record what is actually running | Source state and deployed state are distinguished; working owner features are preserved |
| P0-2 | Back up personal data, templates and tracking; test recovery into a separate directory | A recovery check succeeds without replacing live data; generated-file recovery policy is explicit |
| P0-3 | Record one short owner acceptance checklist and a release/change log | Every subsequent phase can repeat the same core journey |

Do not restart the existing public tunnel. Do not rewrite the profile, scoring priorities or historical applications as incidental cleanup.

### Phase 1: make Omar's shortlist trustworthy

| ID | Work | Done when |
| --- | --- | --- |
| P1-1 | Audit source yield and the top offers using Omar's current criteria | Each reviewed offer has a reason to keep, question or exclude; false exclusions are inspected too |
| P1-2 | Correct duplicates, stale/closed listings and broken application destinations | The reviewed shortlist has no known duplicate or closed listing; blocked links are labeled accurately |
| P1-3 | Correct demonstrated ranking/eligibility errors | Explicit conflicts with Omar's confirmed requirements do not appear as strong recommendations; missing facts remain unknown |
| P1-4 | Make freshness and source failure understandable | Latest successful refresh is visible; a failed source does not silently appear healthy or erase usable prior results |
| P1-5 | Improve owner inventory only where measurements show a gap | A source change adds useful unique opportunities rather than merely more rows |

Initial evaluation: review approximately 30–50 real candidate jobs, plus a small independently found reference sample to detect jobs the system misses. Proposed target: at least 8 of the first 10 recommendations are worth reviewing when enough suitable inventory exists, with no known violation of confirmed non-negotiables. Do not pad results to meet the count.

### Phase 2: make applications consistently usable

| ID | Work | Done when |
| --- | --- | --- |
| P2-1 | Complete generation, preview, edits, regeneration and downloads | One offer can be prepared, revised and reloaded without duplicate cards or lost documents |
| P2-2 | Verify French/English language selection and reviewed translations | Text, template labels and saved state agree with the selected language; missing translations produce an actionable message |
| P2-3 | Verify factuality and PDF quality on real offers | No observed unsupported claims or wrong personal facts in the release sample; summaries, messages and PDFs receive human review |
| P2-4 | Complete real submission tracking and follow-ups | Preparing a document never counts as sending it; marking sent sets the real date; follow-ups use the configured delay |
| P2-5 | Make supplier failures and fallback output explicit | A failed AI call cannot masquerade as successful tailored AI work; the customer can still identify and use a factual fallback |

Release sample: approximately ten real offers covering the owner's role families, preferred contract types and both languages. Include edits, page overflow, missing company information, model failure, refresh and reopening a past application. Real paid provider verification must stay within the configured budget; mocked tests alone cannot certify text quality.

### Phase 3: make daily use dependable

| ID | Work | Done when |
| --- | --- | --- |
| P3-1 | Validate profile/settings input and make important saves atomic | Invalid payloads fail safely; interrupted saves do not destroy the previous profile; profile names cannot overwrite unrelated profiles |
| P3-2 | Persist scan/generation jobs with known outcomes and idempotent retries | Refresh/disconnect/restart leads to a retrievable result or explicit recoverable failure; retry does not duplicate the application |
| P3-3 | Fix critical silent frontend errors and repair lint | Failed saves/loading have useful recovery; declared lint gate passes without blanket suppression |
| P3-4 | Use production serving and operational checks for the personal deployment | Built frontend, production API serving, health checks and rollback are demonstrated with the existing access protection preserved |
| P3-5 | Verify phone and desktop journeys | No observed overflow or blocked core action on representative devices; exercise actual file selection, keyboard and PDF downloads |

**Personal release gate:** use Missora for at least five normal working days without editing files or manually repairing records to complete the core journey. Record real failures as bugs and fix blockers. A seven-day collection window can be used if the job market/source update cadence requires it. This is an observation period, not a promise of interview results.

Omar can start using improvements during phases 1–3. Do not hold his job search until commercial features are ready.

## Release 2 — useful across professions

### Phase 4: prove generalist inventory before extensive onboarding implementation

| ID | Work | Done when |
| --- | --- | --- |
| B4-1 | Evaluate accessible generalist providers and representative direct employers | Access, permitted product use, cost, quotas, description depth and freshness are recorded per source |
| B4-2 | Run a coverage matrix | Test six occupation groups × three locations × two relevant contract patterns; record raw, unique, relevant and actionable counts separately |
| B4-3 | Broaden ingestion and remove unintended software restrictions | General profiles can retrieve appropriate sectors; enabled company feeds do not silently discard non-tech roles |
| B4-4 | Implement reusable inventory refresh, deduplication and expiry handling | New customers can query existing fresh inventory; a full scrape is not a prerequisite for every signup |
| B4-5 | Publish an internal support/coverage matrix | Each occupation/region is marked validated, limited or unsupported, with evidence rather than a global marketing claim |

Proposed evaluation groups: accounting, healthcare, retail, logistics, hospitality and software. They are test groups, not the product's permanent limit. Choose contract patterns appropriate to each occupation.

Evaluate source behavior over at least seven days; a single large response does not prove steady supply. Review top-result relevance and a small independent sample of jobs the system should have discovered. Use the same initial 8/10 relevance target where supply supports it, and record empty searches rather than hiding them in an average.

France Travail access and commercial feed agreements are external dependencies. Record them as such and evaluate alternatives; do not promise a launch date that assumes an unapproved source. Do not enable the entire legacy scraper group without reviewing each source. Account-based/paid product use must fit provider permissions.

**Inventory gate:** representative searches produce useful, current results repeatedly, at an acceptable recorded cost, through sources we can actually operate. If a segment fails, improve its supply or transparently limit availability; onboarding cannot conceal it.

### Phase 5: build onboarding around useful early results

| ID | Work | Done when |
| --- | --- | --- |
| B5-1 | Introduce a validated profile model separating evidence, preferences and uncertain facts | CV extraction cannot turn a desired skill into a claim; prior job titles and skill proficiency require appropriate confirmation |
| B5-2 | Implement CV and no-CV starts, intent and concise profile confirmation | A person can start with role/location or review extracted facts without retyping their CV |
| B5-3 | Ask adaptive questions and capture non-negotiables | The journey asks only relevant initial questions, distinguishes required/preferred and accepts unknown answers |
| B5-4 | Show genuine early matches with explanations and uncertainties | The first shortlist reflects real available jobs; answers visibly improve it; no invented counts or hiring probabilities |
| B5-5 | Add resumable onboarding and explicit feedback | Returning users recover progress; rejection reasons refine the search without silently creating permanent exclusions |
| B5-6 | Generalize document generation and translation review | New non-owner profiles work in supported languages without needing manual JSON edits or inheriting owner-specific facts |

**Experience target:** initial useful shortlist within two minutes for typical users with readable CVs or clear role/location input and adequate inventory. Measure this target rather than treating it as current performance. Verify career changers, first-time workers and sparse profiles as well as polished CVs.

Low-fidelity design and question wording can be prepared while source access is being investigated. Expensive UI implementation follows the inventory evidence and stable data contracts.

## Release 3 — commercially operable subscriptions

### Phase 6: protect and operate customer accounts

| ID | Work | Done when |
| --- | --- | --- |
| C6-1 | Activate real authentication on a stable HTTPS origin | Real login, logout, expiration, role handling and two-account isolation pass; anonymous development workspace selection is unavailable in production |
| C6-2 | Centralize commercial records and coordinate workloads | Transactional account/usage/job data, bounded workers and tenant fairness work across the deployed process model |
| C6-3 | Add CI, error/latency/cost alerts and capacity checks | A failing release is blocked; generation failures and approaching supplier limits are visible before customers report them |
| C6-4 | Demonstrate backups, restore and rollback | Off-machine recovery and application rollback succeed in a separate environment; retention and generated-output policy are documented |
| C6-5 | Complete account export/deletion and customer-facing policies/support | A user can obtain help and manage their data; deletion, retention and billing behavior are defined |

All account security/isolation work is a prerequisite **before any other person's private beta account**, even though it is grouped here for commercial readiness. Durable jobs and production serving begin in release 1; do not postpone those shared foundations merely because this phase also references them.

### Phase 7: beta, one paid plan and launch

| ID | Work | Done when |
| --- | --- | --- |
| C7-1 | Run a supervised beta with approximately 5–10 people across the validated occupations | Observe first-session usefulness, failures, repeat use, support time and actual per-user costs |
| C7-2 | Define one monthly paid offer and clear allowances | Price and allowance reflect measured data/AI/infrastructure/support costs and customer value; internal supplier caps remain separate |
| C7-3 | Implement checkout, billing portal, verified events and transactional entitlements | Payment grants the right allowance; renewal, failed payment, cancellation and reactivation behave consistently |
| C7-4 | Implement usage reservations, idempotency and reconciliation | Failed/retried jobs follow a clear credit policy; duplicate or reordered billing events cannot duplicate credits or corrupt access |
| C7-5 | Exercise the complete payment lifecycle in the provider sandbox | Include failed renewal, period-end cancellation, refunds, duplicate events, job failures and account deletion while subscribed |
| C7-6 | Launch to a bounded first customer cohort | Support and monitoring are staffed; verified coverage and limits match the sales promise; a rollback procedure exists |

Do not bill beta participants unless pricing and paid participation are explicitly agreed. Use feedback to validate willingness to pay before finalizing plan allowances. Avoid unlimited-generation promises while usage/cost distribution remains uncertain.

## Execution rules

- Complete one reviewable milestone at a time. Record its source changes, meaningful checks, known limitations and whether it has been deployed.
- Keep a dated task checklist with statuses: not started, in progress, verified, deployed, or externally dependent. The existence of a test/mock or code path is not a deployed completion state.
- Preserve real personal facts and tracking; test with isolated fixtures. Never invent CV facts. Treat offer text as untrusted input.
- Use existing regression tests, add focused tests for important new behavior, and verify mobile/desktop changes. Run required Python tests before commits.
- Keep operational changes reversible and protect the current working deployment. No source enablement, migration or new infrastructure just to satisfy a diagram.
- Keep the codebase: Flask/React can support this plan. Split modules as responsibility grows; a rewrite is not a prerequisite.

## Deferred until a measured need exists

Automatic application submission, browser autofill extension, interview coach, recruiter marketplace, extensive employer profiles, automatic mailbox integration, numerous subscription tiers, and multi-country launch. The core application remains ready for the user to review and submit manually.

## Effort and immediate next task

This is several weeks of focused implementation and real-world validation, not a weekend polish task. A credible calendar depends on the phase 0 review, owner workflow failures, feed access and observed beta issues. Produce estimates per milestone after those dependencies are investigated; do not invent a fixed finish date now.

**Next task: P0 baseline and P1 shortlist review.** Preserve current work, establish recoverable data, review 30–50 real owner opportunities and a reference sample, and turn the observed failures into a short ranked fix list. In the same initial delivery period, prepare the generalist source evaluation so external access dependencies are discovered early without blocking Omar's daily use.
