# Freelance mission sourcing study — 27 October 2026

## Recommendation

Replace the broad salaried-job scan with a small France-first portfolio: original mission publishers (FreelanceRepublik, Insitoo, Mindquest), one specialist discovery board (Free-Work), and one international structured feed (Himalayas). Add a shortlist of actual client career pages as we verify they accept independent contractors. Use Malt as an inbound profile channel. Evaluate LittleBig Connection and Freelance-Informatique next.

This is an evidence-based shortlist, not a measured claim that these sources produce the most interviews. Validate it in a two-week pilot before investing in many connectors. No application code was changed for this study.

## Target and method

Target: independent freelance only, France first, preferably fully remote; hybrid/on-site feasible around Paris, Lyon and Lille. International clients are in scope when the mission accepts a contractor working from France. No CDI/CDD, temporary employee roles or mandatory salary-portage arrangements.

The existing profile supports three search tracks: Java/Spring Boot backend/fullstack; Python/API/React and applied AI integration; DevOps/CI/CD/containers. Do not equate applied LLM integration with research-level ML expertise.

Research examined official product pages, public mission pages and official feed/API documentation on 27 October. Comparisons below are qualitative judgments tailored to this profile. Platform marketing totals were not used as comparable inventory figures. Search engines and page extraction can expose incomplete or stale views.

The current local scan file contains 37 offers: France Travail 24, LinkedIn 10, WTTJ 2, Remotive 1, all labelled Freelance. These are saved pipeline outputs, not independently verified contract classifications or a market benchmark. Source latency and conversion have not been measured. Direct HTTP probes from the workspace failed DNS resolution for all tested hosts, so production connector reachability remains untested; research used the browsing tool.

## What “direct” must mean

1. **Client-owned:** a mission on the hiring company's own career page or recruitment system. Best provenance; freelance inventory must be established company by company.
2. **Original intermediary:** an agency/platform publishes a mission it is recruiting for. Direct to that recruiter, but the end-client may be confidential and there is still an intermediary.
3. **Discovery board/aggregator:** useful for finding opportunities, but publication can be duplicated, refreshed or misclassified.

Keep original publisher, discovery source, end-client (when disclosed), recruiter, source URL and application URL separately. Never represent an agency as the end-client. Prefer the publisher's canonical listing when independently discovered; preserve any application-link obligations attached to a feed.

## France comparison

| Source | Actual role and evidence | Fit for this search | Collection route and uncertainty | Decision |
|---|---|---|---|---|
| [FreelanceRepublik](https://www.freelancerepublik.com/freelance) | Original recruiting platform with public mission details; own FAQ accepts all experience levels and describes selection and matching | High: Python/React, Java, applied AI; junior and confirmed opportunities exist; hybrid and remote | Public pages readable in research; account/selection for matching/application. No public read API established here. Validate page extraction and permitted use before connector | First pilot |
| [Insitoo](https://insitoo.com/mission-freelance/) | Specialist recruiter publishing its own mission catalogue; geographic search and mission alerts | High for Paris/Lyon/Lille; visible cloud/DevOps and regional missions. Many roles still require substantial experience | Readable public listing pages, pagination, detail pages, official alerts. No public API established | First pilot |
| [Mindquest](https://mindquest.io/en/finance-it-freelancer-jobs?employmentType=Contract) | Specialist recruitment source; separates freelance/permanent and remote/on-site/partial remote; offers criteria alerts | High for IT contracting; use strict contract filter because it also carries salaried work | Public search and alerts verified; production extraction/API not verified | First pilot |
| [Free-Work](https://www.free-work.com/fr/tech-it/jobs) | Specialist IT board used by many different recruiters; mixes freelance and employee jobs | High discovery value; explicit mission, remote, duration and daily-rate fields on many listings | Public listings readable through browsing; this repo records past blocking. Prefer official alerts initially; validate a durable permitted integration | First pilot as discovery, not exclusive source |
| [LittleBig Connection](https://www.littlebigconnection.com/en/rfp/data-science-ai) | Public selected RFPs and platform access for freelance service providers | Promising: budgets and location/work arrangement visible; Lille agent-development example | Public curated sample exists; full inventory and applications may need account. No general public feed established | Second wave; inspect software/cloud categories |
| [Freelance-Informatique](https://www.freelance-informatique.fr/) | Specialist mission platform; public recent missions with skills, location and duration | Good supplementary France coverage; remote-labelled listings exist | Homepage readable; detail coverage, feed availability and automation permission not established | Second wave |
| [LeHibou](https://www.lehibou.com/freelance) | Matching/intermediary with long daily-rate missions and remote filters | Relevant, but expert positioning and disclosed average experience make it a less certain first channel for this profile | Public search extraction did not expose useful results in research. FAQ lists company structures or salary portage; acceptance of the user's exact independent status must be confirmed | Profile/manual channel; conditional pilot |
| [Malt](https://www.malt.fr/c/freelancers) | Clients find freelancer profiles and send proposals; direct discussion happens inside the platform | Worth maintaining for inbound opportunities; no promise of immediate volume | Profile, availability and incoming proposals. Not a dependable public mission feed; no public feed API established | Inbound channel, outside scan |
| [HiTechPros](https://freelance.hitechpros.com/) | Network of clients, ESNs and independent professionals; advertises free freelancer access and no commission | Potential access to original requests, but counterparties/intermediary chains vary | Account required by its terms; research extraction showed a JavaScript shell. No public read API established | Account-led evaluation later |
| [Computer Futures](https://www.computerfutures.com/fr-fr/) | Recruiter-owned listings; current homepage includes a Python/Data Engineer consulting role in Paris | Useful original-recruiter candidate; consulting label alone does not confirm independent status or full remote | Public pages, CV submission; actual contract model must be checked per mission | Small supplementary watchlist |
| [Comet](https://app.comet.co/) | Current app says personal space is closed and directs mission seekers to send a CV; older help still describes a dashboard | Possible recruiter channel; current web evidence conflicts with old workflow | Do not build against old onboarding instructions or assume a browsable mission feed | Manual only until clarified |
| [Collective.work](https://public.collective.work/jobs/fr) | Current public product explicitly combines jobs from many sites, freelance and permanent; also has individual project pages | Useful occasional discovery; not a universal original-client source | Determine provenance per listing; avoid rebuilding another layer of aggregation | Not core for this refonte |

“Publicly readable” means only that research could read the page. It does not establish an API contract, reliable extraction from the deployment host, or blanket republication permission.

## International and smaller-project options

| Source | Fit and limitations | Technical/access evidence | Decision |
|---|---|---|---|
| [Himalayas](https://himalayas.app/api) | Strong integration candidate: Contractor filter, France/worldwide search, country/timezone restrictions. Includes direct posts and career-page-sourced jobs; not all listings are freelance | Official search/browse APIs, documented fields, daily refresh. Preserve source attribution and supplied applicationLink under [API terms](https://himalayas.app/terms) | First international connector pilot |
| [We Work Remotely](https://weworkremotely.com/remote-job-rss-feed) | Useful remote discovery; contract roles still need location and independent-status checks | Official category RSS feeds with link attribution; site exposes Contract category | Second international feed |
| [Remotive](https://github.com/remotive-com/remote-jobs-api) | Already integrated; remote jobs include employees, contractors and geographic restrictions, so useful volume may be small | Official API, required source/backlink, 24-hour delay, recommends at most four fetches/day | Keep cached as supplementary source |
| [Remote OK](https://remoteok.com/legal) | Remote discovery supplement; no matched inventory/yield benchmark in this study | Official terms require linking back for API/site-data use; production API extraction not tested | Defer until incremental yield justifies it |
| [freelancermap](https://www.freelancermap.de/projekt/junior-python-developer-data-scientist-m-w-d) | Actual junior Python remote example exists, but that example requires good German, absent from the current profile | Public mission detail; account/feed access not assessed | Optional international trial, strict language filter |
| [Upwork](https://www.upwork.com/pricing/freelancer) | Suitable for scoped Python/API/AI projects; assess competition and acquisition spend separately from long missions | Official pricing lists paid proposal Connects and variable freelancer service fees. No public feed integration verified | Controlled manual experiment, no scraper priority |
| [Codeur](https://www.codeur.com/pages/tarifs-codeur-com) | France-oriented scoped projects; different sales process from long daily-rate missions | Official terms of pricing: subscription starts at €31.90 HT/month to propose; 4% project commission, minimum €5 HT | Optional budgeted test; not core |

Himalayas details and refresh/rate guidance come from its [API documentation](https://himalayas.app/api). WWR syndication comes from its [official RSS page](https://weworkremotely.com/remote-job-rss-feed). Remote location and contract eligibility must survive normalization; “Contractor” is a candidate signal, not proof of compatibility with a French independent business.

## Concrete findings that affect product design

- **A relevant mission can be older than our cutoff.** [FreelanceRepublik's Python/React/GCP junior mission](https://www.freelancerepublik.com/missions/developpeur-fullstack-python-react-gcp-junior-h-f-8fd81263) is dated 6 October, accepts 1–4 years, and offers 2–3 remote days/week in Saint-Ouen. Python/React/API/AI overlaps with the profile; GCP experience needs honest checking. It was publicly listed during research, but application availability is not independently confirmed. The current 14-day rule can discard it.
- **Reposts can look newer than the original.** Free-Work's researched catalogue shows that same title under ODHCOM/FreelanceRepublik dated 27 October, while the publisher's page says 6 October. This is evidence of a likely duplicate/repost, not proof of a new mission. Store original publication, update date and first/last seen separately. [Free-Work catalogue](https://www.free-work.com/fr/tech-it/jobs).
- **Full remote can still require travel.** [A FreelanceRepublik backend role](https://www.freelancerepublik.com/missions/developpeur-back-end-senior-f-h-d4c79eb4) says full remote plus one monthly trip to Aix. It is also senior and asks for technologies outside the strongest profile. Use it as a classification example, not a recommended application.
- **Geographically viable does not mean technically matched.** LittleBig's [AI catalogue](https://www.littlebigconnection.com/en/rfp/data-science-ai) includes a hybrid Lille agent-development mission at €450–550/day, but it emphasizes TypeScript. Source selection must preserve actual skill requirements, not just “AI” keywords. Its listed November start is not independent confirmation of current availability.
- **Profile channels and feeds need different treatment.** Malt describes incoming client proposals, while Comet's app currently offers CV submission. Track these channels separately from fetched listings rather than reporting empty scans as failures. [Malt workflow](https://www.malt.fr/resources/article/recherche-directe-ou-depot-de-projet-dou-me-viennent-les-nouvelles-opportunites), [Comet current app](https://app.comet.co/).

## Direct end-client monitoring

Build a verified watchlist, starting with a small number of companies that explicitly publish independent-contractor missions fitting the profile. Do not scrape hundreds of ordinary career pages and hope CDI roles become freelance.

[Greenhouse's official Job Board API](https://docs.greenhouse.io/job-board.html) offers public GET listings and can include descriptions in one request. [Lever's official Postings API](https://github.com/lever/postings-api) provides public published listings per employer. Both require employer identifiers: neither is a global freelance search engine. Ashby is another candidate, but its public API documentation could not be retrieved during this research and is not treated as a validated integration here.

These systems are technical routes, not proof that a company hires freelancers. An original recruiter may produce more useful near-term opportunities than a direct-client board. Rank directness as a benefit after eligibility and skill fit.

## Proposed changes to the existing source portfolio

Disable CSP in the freelance scan; it targets public-service employment in the current collector. Move APEC, PMEjob, HelloWork, Adzuna and broad WTTJ searches out of the default path unless a pilot shows unique, confirmed freelance yield. Keep France Travail only as a separate explicitly independent-work fallback; its large share of the current saved results does not prove superior quality. Use LinkedIn for targeted recruiter/company discovery and saved alerts rather than depending on a broad guest-page scraper.

Do not remove existing connectors until replacements pass the pilot. Source-level enable/disable controls should make this reversible.

## Filtering and acquisition design

Hard gates: an independent arrangement is explicitly offered; workplace/location are feasible; required language is supported; application is open or marked for verification. A listing offering both CDI and freelance remains valid through its freelance option. “Contract,” CDD, interim, consulting and portage alone are not interchangeable with independent freelance. Unknown contract status goes to a review queue, not the confirmed feed.

Preferences: full remote from France, then hybrid/on-site in Paris/Lyon/Lille; skill fit and reachable experience expectations. Preserve worldwide and Europe labels as stated and verify France acceptance; do not assume EU coverage from an unrelated city name. Keep monthly travel and onboarding attendance as separate fields.

Replace the blanket seniority-word rejection with evidence-based review. A word such as “confirmed” or a reference to a senior teammate should not automatically discard a viable mission. Preserve mandatory experience ranges and actual gaps without inventing skills or claiming qualifications.

Fetch summaries first, exclude known employee roles, deduplicate, then fetch details only for viable candidates. Use official APIs/RSS where available, otherwise verified public extraction or user-provided alert/manual imports. No assumed private endpoints. Cache by source, honor refresh guidance, set source deadlines, and return available results progressively. An empty successful scan must replace the previous snapshot instead of leaving old offers displayed as current.

## Two-week validation before choosing permanent sources

Start with FreelanceRepublik, Insitoo, Mindquest, Free-Work alerts/discovery and Himalayas Contractor results for France/worldwide. Keep Malt availability/profile work alongside this, outside the scanner. Test at least one representative listing page and pagination path per HTML source from the actual deployment environment before implementation commitment.

For each source, record fetched count, confirmed independent offers, unique suitable missions after cross-source deduplication, France/remote eligibility certainty, availability/closure status, missing fields, fetch duration, failures and manual correction time. Record applications, substantive recruiter replies, interviews and spend. Show denominators: one interview from two applications differs from one out of fifty; do not infer reliable conversion rates from tiny samples.

Measure success primarily by qualified replies and interviews, with unique actionable missions and maintenance cost as early signals. A source returning 200 reposts should not beat a publisher returning three suitable originals. Set speed targets only after a real connector baseline; the workspace network limitation prevented a latency benchmark here.

The first implementation should therefore be a source registry and five-source pilot with provenance, a review queue and progressive results. Broaden only where a source supplies unique relevant opportunities.
