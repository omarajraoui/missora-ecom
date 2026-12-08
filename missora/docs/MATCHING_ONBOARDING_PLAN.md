# Missora: broad job matching and fast onboarding

Product direction confirmed by Omar, 16 November 2026: serve people searching across professions, not only software developers. First-session job quality and an impressive, fast onboarding experience are core requirements. Collect enough relevant information to personalize matching without turning entry into a long questionnaire.

This supersedes the audit's suggested tech-only starting audience. It is an implementation plan, not a claim that the following features already exist.

## Current findings

- Follow-up inventory inspection: **non-software searches use only Remotive by default** (`src/scraper/__init__.py:2322–2345`). Company feeds and France Travail are gated on software profiles. Adzuna, APEC, CSP and PMEjob require `SCAN_LEGACY_SOURCES=1`, which is unset locally. This is a stronger limitation than merely tech-heavy inventory.
- The local Remotive response cached on 15 November contains 16 jobs across all categories, all remote; this is the observed response, not a measurement of the provider's full commercial catalogue. It cannot establish local retail, healthcare, hospitality or logistics coverage.
- Existing company boards are selected tech employers; the company-feed parser also filters titles. Broader company coverage needs both new employers and generalized extraction, not merely enabling the current feed for general profiles.
- Remotive's public API documentation disallows requiring signups/email collection to display its listings and directs users to a private paid API for other access arrangements. Confirm an appropriate agreement before relying on it for the intended account-based subscription product: https://github.com/remotive-com/remote-jobs-api.
- France Travail's official API directory entry currently says the offers API is no longer exposed on francetravail.io while distribution/reuse arrangements are reviewed. Do not make the launch depend on assumed access: https://www.data.gouv.fr/dataservices/api-offres-demploi.
- Adzuna explicitly provides keyword/location job search and website display through its API. It is a candidate for a generalist supply evaluation, not confirmed usable production inventory for Missora; establish credentials, permitted use, quotas, freshness, description completeness and measured French occupation coverage: https://developer.adzuna.com/.
- Generic onboarding and matching already exist, with accounting and nursing fixtures in `tests/test_general_profile.py`.
- Current onboarding asks users to review skills and then fill search fields before seeing jobs. It does not show a personalized live shortlist during the journey.
- `suggest_answers` currently defaults every extracted skill to mastered, includes previous job titles as search targets, and defaults to accepting remote work. These are suggestions, not established user intent or proficiency, and should require correction/confirmation.
- Matching still contains software-oriented assumptions, including shared title and description exclusions. Generalizing the form does not establish reliable support for all professions.
- The saved feed and source mix are heavily weighted toward technology/freelance work. France Travail currently reports unavailable API access. Broader source coverage is a prerequisite for useful non-tech recommendations.
- Profiles currently lack a complete structured model for occupation-specific tasks, credentials, schedules, relevant experience, commute tolerance and user-ranked priorities.

## First milestone

An accountant, a nurse, a retail worker, a logistics worker, a hospitality worker and a developer can each complete the same core journey, with appropriate questions and genuinely relevant live jobs when coverage exists. These are proposed evaluation groups, not guaranteed supported categories.

Choose which occupation-specific facts to confirm from the actual target role and listing requirements. Do not apply a software skill vocabulary to every profession. For the existing French market, investigate ROME as a common occupation/competency vocabulary; ESCO can support multilingual normalization. Neither supplies live job inventory or proves eligibility by itself.

Primary references:
- https://www.francetravail.fr/employeur/vos-recrutements/le-rome-et-les-fiches-metiers.html
- https://esco.ec.europa.eu/en/about-esco/what-esco

## Proposed onboarding journey

1. **Start with intent.** Upload/paste a CV, or enter the desired job and city without a CV. Ask whether the person wants similar work, progression or a change of career. Do not require a full identity/contact form to browse matches.
2. **Show understanding.** Render a concise editable profile card: relevant experience, key duties/skills, qualifications found and suggested target roles. Link extracted facts to their CV evidence. Label uncertain interpretations and ask for confirmation. Historical roles are not automatically future preferences.
3. **Confirm the essentials.** Target role(s), location/commute, contract/hours, important pay floor and non-negotiables. Distinguish “required” from “preferred”; allow “not sure.” Begin retrieving jobs once role and location are known.
4. **Ask a few adaptive questions.** Select only questions that could materially change the shortlist, typically 2–4 initially. Examples: shift preferences for hospitality, qualification confirmation for a role that requests it, equipment experience for logistics, client/account scope for sales, or technologies for development. Offer “skip” and explain the effect when material.
5. **Show the first shortlist.** Show 3–5 actual jobs as soon as available, with concise evidence-based reasons, important unknowns and job freshness. Update as answers arrive. Never fabricate counts or substitute fixtures when live coverage is weak.
6. **Learn from useful actions.** Let users save or reject a role with a reason, distinguish an offer-specific rejection from a lasting preference, and make profile changes visible/undoable. An application being saved does not prove the candidate has its required skills.

“Wow” should come from accurate understanding, relevant suggestions and visible improvement—not just animation. Example: “Your customer-facing experience may also fit these adjacent roles; would you like to include them?” Present the evidence and let the user decide.

## Profile model

Keep three distinct groups:

| Group | Examples | Treatment |
| --- | --- | --- |
| Professional evidence | Tasks performed, relevant role durations, education, skills used, languages, credentials | Store source, extraction confidence and confirmation state; never convert desired skills into CV facts |
| Search preferences | Desired roles, career direction, location/commute, pay basis and floor, schedules, hours, contracts, availability, sectors | Record explicit choices and whether each is required or preferred |
| Feedback | Saved/rejected jobs and reasons, corrections, explicitly confirmed preference changes | Use to refine ranking; do not silently turn every interaction into a hard exclusion |

Experience must be role-relevant and account for overlapping jobs. Normalize compensation units while preserving the original period/currency. Collect current credential status only where relevant; do not infer it from an old course or assume that a job title proves it.

Obtain missing information progressively when it resolves an actual uncertainty. Name, phone, full address and current salary are not prerequisites for initial matching. Work eligibility can be asked in job-relevant terms when needed without using nationality as a proxy. Avoid collecting unrelated personal details merely to make the profile appear complete.

## Matching pipeline

1. **Inventory:** establish sources that supply the requested profession and region. Show a coverage limitation when there are too few trustworthy results. Improving ranking cannot create missing jobs.
2. **Offer quality:** preserve provenance, normalize title/contract/location/pay/schedule, deduplicate, check freshness and final application destination. Distinguish absent fields from explicit restrictions.
3. **Compatibility:** evaluate confirmed non-negotiables against stated requirements. Separate known conflicts, compatible criteria and facts needing confirmation. Unknown requirements must not automatically become passes or exclusions.
4. **Relevance:** compare tasks, role-specific experience and transferable skills, then apply the person's stated preferences. Use semantic retrieval alongside structured checks rather than letting a model invent one overall match percentage.
5. **Explanation:** show 2–3 specific reasons and the most important caveat. Keep recommendation strength separate from confidence in the available evidence. Never present fit as probability of hiring.
6. **Learning:** collect correction/rejection reasons, measure changes, and keep a fixed evaluation set to prevent optimizing one occupation at another's expense.

Use a shared core with occupation-specific criteria, rather than disconnected bespoke apps or one universal keyword list. Existing owner preferences and verified profile facts must remain preserved.

## Performance and honest empty states

- Prepare a reusable, fresh job index where source access permits, then personalize retrieval; avoid blocking every new user on a full multi-source scrape.
- Run extraction, retrieval and enrichment asynchronously with durable status and bounded resources. Persist answers so returning users can resume.
- Proposed target: most users with a readable CV or a clear role/city reach an initial useful shortlist within two minutes. Measure extraction and inventory retrieval separately; this is a target, not current performance.
- If sources are slow, show genuine progress and already-verified results. If there are no suitable jobs, explain whether coverage, location, pay or another restriction caused it and offer an explicit controlled adjustment.
- Offer a no-CV path and accessible mobile interactions. Confirming extracted information should be substantially easier than retyping it.

## Evaluation before claiming broad support

Build an initial reviewed benchmark, for example six occupation groups × five representative profiles × twenty candidate jobs. Include career changers, first-time workers, part-time seekers, different seniorities, ambiguous titles and sparse listings. This is a proposed starting sample, not statistical proof of quality.

Label suitable, plausible-with-questions and unsuitable jobs, with reasons. Evaluate both the visible shortlist and jobs wrongly filtered out. Add source coverage checks for each occupation/region; mocked nurse/accountant fixtures do not prove real inventory quality.

Measure:
- Relevant jobs among the top ten, per occupation and region.
- Confirmed non-negotiable violations and unknown requirements mislabeled as satisfied.
- Duplicates, expired jobs and broken application destinations.
- Profile extraction corrections and relevant jobs wrongly excluded.
- Time to first useful shortlist and abandonment at each onboarding step.
- Saves, application intent and explicit user usefulness feedback; clicks alone are insufficient.

Set acceptance thresholds before testing and report weak categories independently. Fewer appropriate jobs are preferable to padding a shortlist with unsuitable ones.

## Implementation order

1. **Prove supply first:** evaluate accessible generalist feeds plus representative direct employers across occupation × location × contract searches. Count raw jobs, unique jobs, active application destinations, relevant jobs and description completeness separately. Establish usage permissions and operating cost. Do not turn on the entire legacy scraper group as a substitute for evaluating each source.
2. Define the shared profile/offer schemas, validate incoming data and assemble the cross-occupation evaluation set.
3. Separate confirmed constraints, preferences and uncertain evidence in matching; remove unintended software-only assumptions from generic paths.
4. Implement the adaptive onboarding and early shortlist, backed by reusable inventory and durable jobs. Keep a no-CV path and resumable answers.
5. Test real journeys and relevance across the proposed occupation groups; improve the weakest sources and rules before broad launch claims.
6. Introduce billing once the first-session experience and repeatable customer value are demonstrated. Account protection and reliable data handling remain prerequisites throughout.
