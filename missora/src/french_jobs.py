"""Public French mission catalogues, cached and parsed without private endpoints."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
import requests

CACHE = Path(__file__).resolve().parents[1] / 'data/source_cache'
HEADERS = {'User-Agent': 'ITKeys/1.0 (personal freelance mission reader)', 'Accept-Language': 'fr-FR,fr;q=0.9'}


DEFAULT_FREEWORK_SKILLS = ('java', 'python', 'react', 'devops')
FETCH_INTERVAL = 1.5
_last_fetch = [0.0]


def fetch_public(url):
    if urlsplit(url).hostname not in ('www.free-work.com', 'www.freelancerepublik.com'):
        raise ValueError('Domaine de source non autorisé')
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha256(url.encode()).hexdigest() + '.html')
    if path.exists() and time.time() - path.stat().st_mtime < 21600:
        return path.read_text()
    # Polite pace: one network request every 1.5 s, and one wait when the site asks to slow down.
    elapsed = time.monotonic() - _last_fetch[0]
    if elapsed < FETCH_INTERVAL:
        time.sleep(FETCH_INTERVAL - elapsed)
    response = requests.get(url, headers=HEADERS, timeout=(5, 20))
    if response.status_code == 429:
        try:
            wait = min(int(response.headers.get('Retry-After', '20')), 60)
        except ValueError:
            wait = 20
        time.sleep(wait)
        response = requests.get(url, headers=HEADERS, timeout=(5, 20))
    _last_fetch[0] = time.monotonic()
    response.raise_for_status()
    if len(response.text) < 500 or 'captcha' in response.text[:1000].lower():
        raise RuntimeError('Catalogue inaccessible ou page de protection')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(response.text)
    os.replace(temporary, path)
    return response.text


def _date(value):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).date().isoformat()
    except (ValueError, AttributeError):
        return None


def parse_freework(html):
    soup = BeautifulSoup(html, 'html.parser')
    script = soup.find('script', id='__NUXT_DATA__')
    if not script:
        raise ValueError('Free-Work : données du catalogue absentes')
    data = json.loads(script.get_text())

    def decode(index, depth=0):
        if depth > 16 or not isinstance(index, int) or index < 0 or index >= len(data):
            return None
        value = data[index]
        if isinstance(value, dict):
            return {k: decode(v, depth + 1) for k, v in value.items()}
        if isinstance(value, list):
            return [decode(v, depth + 1) for v in value]
        return value

    offers, seen = [], set()
    for index, item in enumerate(data):
        if not isinstance(item, dict) or not {'title', 'contracts', 'description', 'slug'} <= item.keys():
            continue
        job = decode(index)
        kinds = job.get('contracts') or []
        if not ({'contractor', 'permanent'} & set(kinds)) or job.get('id') in seen:
            continue
        contract = 'Freelance' if 'contractor' in kinds else 'CDI'
        if contract == 'Freelance' and 'permanent' in kinds:
            contract = 'Freelance, CDI'
        seen.add(job.get('id'))
        route = (job.get('cardProps') or {}).get('to')
        if isinstance(route, dict):
            route = route.get('path')
        # Prefer the actual public link from the HTML over reconstructing slugs.
        anchor = next((a for a in soup.select('a[href*="/job-mission/"]')
                       if a['href'].rstrip('/').endswith('/' + job['slug'])), None)
        url = urljoin('https://www.free-work.com', anchor['href']) if anchor else None
        if not url:
            continue
        published = _date(job.get('publishedAt'))
        duration_unit = {'day': 'jours', 'month': 'mois', 'year': 'an' if str(job.get('durationValue')) == '1' else 'ans'}.get(job.get('durationPeriod'))
        offer = {'title': job['title'], 'company': (job.get('company') or {}).get('name', ''),
                 'duration': f"{job['durationValue']} {duration_unit}" if job.get('durationValue') and duration_unit else None,
                 'skills_listed': [item.get('name') for item in (job.get('skills') or []) if isinstance(item, dict) and item.get('name')],
                 'url': url, 'source_url': url, 'source': 'freework', 'contract': contract,
                 'description': BeautifulSoup(job.get('description') or '', 'html.parser').get_text(' ', strip=True),
                 'location': (job.get('location') or {}).get('label', ''),
                 'remote': job.get('remoteMode') if job.get('remoteMode') in ('full', 'partial', 'none') else '',
                 'salary': job.get('dailySalary') or '', 'experience_min': None,
                 'published_at': published, 'fetched_at': datetime.now(timezone.utc).isoformat(),
                 'availability_status': 'unverified', 'language': 'fr'}
        offers.append(offer)
    return offers


# Free-Work's experience levels, as its offer pages label them, and the lower bound in years.
FREEWORK_LEVEL_YEARS = {'junior': 1, 'intermediate': 2, 'senior': 5, 'expert': 10}
LEVELS_PATH = Path(__file__).resolve().parents[1] / 'data/freework_levels.json'


def parse_freework_level(html):
    """The experience level an offer page states ('senior' for "5 à 10 ans"), or None."""
    script = BeautifulSoup(html, 'html.parser').find('script', id='__NUXT_DATA__')
    if not script:
        return None
    data = json.loads(script.get_text())
    for value in data:
        if isinstance(value, dict) and isinstance(value.get('experienceLevel'), int) and 0 <= value['experienceLevel'] < len(data):
            level = data[value['experienceLevel']]
            if level in FREEWORK_LEVEL_YEARS:
                return level
    return None


def add_freework_levels(offers, budget_seconds=180, fetch=None):
    """Reads the experience level on the page of each Free-Work offer still in the running.

    The search pages leave it out. A level never changes, so each page is read
    once and remembered; one page per second keeps the reading light."""
    fetch = fetch or fetch_public
    try:
        known = json.loads(LEVELS_PATH.read_text())
    except (OSError, ValueError):
        known = {}
    started, read = time.monotonic(), 0
    for offer in offers:
        if offer.get('source') != 'freework' or offer.get('experience_min') or offer.get('verdict') == 'skip':
            continue
        url = offer.get('source_url') or offer.get('url')
        if url not in known:
            if time.monotonic() - started > budget_seconds:
                break
            try:
                known[url] = parse_freework_level(fetch(url))
            except (requests.RequestException, RuntimeError, ValueError):
                continue
            read += 1
            time.sleep(1)
        if known.get(url):
            offer['experience_level'] = known[url]
            offer['experience_min'] = FREEWORK_LEVEL_YEARS[known[url]]
    temporary = LEVELS_PATH.with_suffix('.tmp')
    temporary.write_text(json.dumps(known))
    os.replace(temporary, LEVELS_PATH)
    return read


def scrape_freework(max_pages=1, skills=None, permanent=False):
    """Freelance missions, plus permanent jobs (CDI) when the user also accepts them."""
    offers = []
    for contracts in ('contractor', 'permanent') if permanent else ('contractor',):
        for skill in DEFAULT_FREEWORK_SKILLS if skills is None else skills:
            for page in range(1, min(max_pages, 2) + 1):
                url = f'https://www.free-work.com/fr/tech-it/jobs/{skill}?contracts={contracts}&page={page}'
                found = parse_freework(fetch_public(url))
                offers.extend(found if permanent else [offer for offer in found if 'Freelance' in offer['contract']])
    return offers


def parse_freelancerepublik_detail(html, url, metadata=None):
    soup = BeautifulSoup(html, 'html.parser')
    for node in soup.select('script[type="application/ld+json"]'):
        try:
            payload = json.loads(node.get_text())
        except ValueError:
            continue
        records = payload if isinstance(payload, list) else payload.get('@graph', [payload])
        for job in records:
            if not isinstance(job, dict) or job.get('@type') != 'JobPosting':
                continue
            employment = job.get('employmentType') or []
            if isinstance(employment, str):
                employment = [employment]
            if not any(str(kind).upper() in ('CONTRACTOR', 'FREELANCE') for kind in employment):
                return None
            locations = job.get('jobLocation') or {}
            if isinstance(locations, list):
                locations = locations[0] if locations else {}
            description = BeautifulSoup(job.get('description') or '', 'html.parser').get_text(' ', strip=True)
            return {**(metadata or {}), 'title': job.get('title', ''), 'description': description,
                    'company': (job.get('hiringOrganization') or {}).get('name') or 'FreelanceRepublik',
                    'source': 'freelancerepublik', 'source_url': url, 'url': url,
                    'contract': 'Freelance', 'language': 'fr',
                    'location': (locations.get('address') or {}).get('addressLocality', ''),
                    'published_at': _date(job.get('datePosted')), 'valid_through': _date(job.get('validThrough')),
                    'fetched_at': datetime.now(timezone.utc).isoformat(),
                    'availability_status': 'unverified', 'experience_min': None}
    raise ValueError('FreelanceRepublik : fiche JobPosting absente')


def scrape_freelancerepublik(max_detail=20):
    html = fetch_public('https://www.freelancerepublik.com/freelance')
    soup = BeautifulSoup(html, 'html.parser')
    offers = []
    from src.document_quality import normalized
    for card in soup.select('a.jobboard-card[href*="/missions/"]'):
        title = card.select_one('h3')
        title = title.get_text(' ', strip=True) if title else ''
        lower = normalized(title)
        if not re.search(r'developp|python|java|react|devops|automati|\bia\b|full.?stack', lower):
            continue
        if re.search(r'\b(senior|lead|expert|architecte|responsable)\b', lower):
            continue
        url = urljoin('https://www.freelancerepublik.com', card['href'])
        mode = card.select_one('[data-jb="lieu"]')
        mode = normalized(mode.get_text()) if mode else ''
        remote = 'partial' if 'hybride' in mode else 'full' if 'remote' in mode else ''
        result = parse_freelancerepublik_detail(fetch_public(url), url, {'remote': remote})
        if result:
            offers.append(result)
        if len(offers) >= max_detail:
            break
    return offers
