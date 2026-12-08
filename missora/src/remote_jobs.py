"""International remote feed. See https://github.com/remotive-com/remote-jobs-api."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup


def scrape_himalayas():
    """Official contractor search API; retain its application link and attribution."""
    cache = Path(__file__).resolve().parents[1] / 'data' / 'himalayas_cache.json'
    if cache.exists() and time.time() - cache.stat().st_mtime < 86400:
        jobs = json.loads(cache.read_text())
    else:
        jobs = {}
        for query in ('java', 'python', 'react', 'devops', 'automation'):
            # A few pages per query, well inside the API's limits (60 requests a minute); stop at the last page.
            for page in range(1, 4):
                response = requests.get('https://himalayas.app/jobs/api/search', params={
                    'country': 'FR', 'employment_type': 'Contractor',
                    'seniority': 'Entry-level,Mid-level', 'q': query,
                    'sort': 'recent', 'page': page,
                }, timeout=20)
                response.raise_for_status()
                found = response.json().get('jobs', [])
                for job in found:
                    if job.get('guid'):
                        jobs[job['guid']] = job
                if len(found) < 20:
                    break
                time.sleep(1)
        cache.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache.with_suffix('.tmp')
        temporary.write_text(json.dumps(jobs))
        os.replace(temporary, cache)
    if isinstance(jobs, dict):
        jobs = jobs.values()
    return himalayas_offers_from_jobs(jobs)


def himalayas_offers_from_jobs(jobs, now=None):
    """Keep only unexpired contractor listings compatible with France's UTC+1 baseline."""
    offers = []
    now = now or datetime.now(timezone.utc).timestamp()
    for job in jobs:
        if job.get('employmentType') != 'Contractor' or not job.get('applicationLink'):
            continue
        restrictions = job.get('locationRestrictions') or []
        if restrictions and not any(str(country).lower() in ('fr', 'france') for country in restrictions):
            continue
        timezones = job.get('timezoneRestrictions') or []
        if timezones and 1 not in timezones:
            continue
        if job.get('expiryDate') and job['expiryDate'] <= now:
            continue
        if 'Senior' in (job.get('seniority') or []) or any(
            level in (job.get('seniority') or []) for level in ('Manager', 'Director', 'Executive')):
            continue
        updated = job.get('pubDate') or now
        description = BeautifulSoup(job.get('description') or job.get('excerpt') or '', 'html.parser').get_text(' ', strip=True)
        offers.append({
            'title': job.get('title', ''), 'company': job.get('companyName', ''),
            'url': job['applicationLink'], 'source_url': job.get('guid', ''), 'source': 'himalayas',
            'description': description[:6000], 'contract': 'Freelance', 'remote': 'full',
            'location': 'France' if restrictions else 'Worldwide',
            'days_ago': max(0, int((now - updated) // 86400)),
            'experience_min': None,
            'seniority': job.get('seniority') or [],
            'source_note': 'Contractor selon Himalayas ; vérifier le statut indépendant accepté depuis la France.',
            'eligibility_note': 'Pays et fuseau France compatibles selon l’API ; vérifier les conditions sur la fiche.',
        })
    return offers


def scrape_remotive():
    # Shared cache: upstream recommends at most four requests per day.
    cache = Path(__file__).resolve().parents[1] / 'data' / 'remotive_cache.json'
    if cache.exists() and time.time() - cache.stat().st_mtime < 21600:
        payload = json.loads(cache.read_text())
    else:
        response = requests.get('https://remotive.com/api/remote-jobs', timeout=25)
        response.raise_for_status()
        payload = response.json()
        cache.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache.with_suffix('.tmp')
        temporary.write_text(json.dumps(payload))
        os.replace(temporary, cache)
    offers = []
    for job in payload.get('jobs', []):
        try:
            published = datetime.fromisoformat(job['publication_date'].replace('Z', '+00:00'))
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            days = max(0, (datetime.now(timezone.utc) - published).days)
        except (KeyError, ValueError, TypeError):
            continue
        kind = job.get('job_type', '')
        offers.append({
            'title': job.get('title', ''), 'company': job.get('company_name', ''),
            'url': job.get('url', ''), 'source': 'remotive',
            'description': BeautifulSoup(job.get('description', ''), 'html.parser').get_text(' ', strip=True),
            'location': job.get('candidate_required_location') or 'Localisation a verifier',
            'contract': {'freelance': 'Freelance', 'contract': 'Contract', 'full_time': '', 'internship': 'Stage'}.get(kind, kind),
            'remote': 'full', 'days_ago': days, 'salary': job.get('salary', ''),
            'eligibility_note': 'Verifier les pays acceptes et les conditions de collaboration depuis la France.',
        })
    return offers
