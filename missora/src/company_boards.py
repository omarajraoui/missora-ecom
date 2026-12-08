"""Offers published on companies' own career sites, through the public job-board feeds of their ATS.

Lever, Greenhouse, Ashby, SmartRecruiters and Workable publish these feeds for
career pages and job boards to read; one request per company and scan. The
companies to follow are listed in data/company_boards.json. Only software roles
located in France (or remote from France) are kept; qualification does the rest.
"""
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests

BOARDS_PATH = Path(__file__).resolve().parents[1] / 'data' / 'company_boards.json'
HEADERS = {'User-Agent': 'Missora job search (personal use)', 'Accept': 'application/json'}
TIMEOUT = 15
SOFTWARE_TITLE = re.compile(
    r'\b(d[ée]velopp|developer|engineer|ing[ée]nieur|software|full[ -]?stack|front[ -]?end|back[ -]?end|'
    r'java|react|devops|sre|platform|web)\w*', re.I)
NOT_SOFTWARE = re.compile(r'\b(sales|account|marketing|recruit|talent|finance|legal|designer|product manager|data analyst|support)\b', re.I)
FRANCE = re.compile(r'\b(france|paris|lyon|lille|marseille|nantes|bordeaux|toulouse|nice|montpellier|rennes|grenoble|'
                    r'strasbourg|sophia|aix|la d[ée]fense|issy|boulogne|levallois|neuilly|saint[- ]denis|villeneuve)\b', re.I)


def _text(markup):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', markup or '')).split())


def _keep(title, location):
    return bool(SOFTWARE_TITLE.search(title or '')) and not NOT_SOFTWARE.search(title or '') and bool(FRANCE.search(location or ''))


def _contract(value):
    value = (value or '').lower()
    if re.search(r'freelance|contract|contractor|prestataire', value):
        return 'Freelance'
    if re.search(r'intern|stage|alternance|apprenti', value):
        return 'Stage'
    if re.search(r'cdd|temporary|fixed', value):
        return 'CDD'
    if re.search(r'cdi|permanent|full[ -]?time|regular', value):
        return 'CDI'
    # An unstated contract stays unknown; a company career site in France almost always means CDI, but that is not a fact.
    return ''


def _offer(board, title, url, location, description, contract='', remote='', published=None):
    return {'title': title, 'company': board['company'], 'description': description[:12000], 'url': url, 'source_url': url,
            'apply_url': url, 'source': 'company', 'ats': board['ats'], 'contract': _contract(contract), 'location': location,
            'remote': remote, 'salary': '', 'experience_min': None, 'published_at': published,
            'fetched_at': datetime.now(timezone.utc).isoformat(), 'availability_status': 'unverified', 'language': 'fr'}


def _lever(board, get):
    host = 'api.eu.lever.co' if board.get('region') == 'eu' else 'api.lever.co'
    offers = []
    for job in get(f"https://{host}/v0/postings/{board['slug']}?mode=json").json():
        categories = job.get('categories') or {}
        location = categories.get('location') or ', '.join(categories.get('allLocations') or [])
        if _keep(job.get('text'), location):
            published = datetime.fromtimestamp(job['createdAt'] / 1000, timezone.utc).date().isoformat() if job.get('createdAt') else None
            remote = {'remote': 'full', 'hybrid': 'partial', 'on-site': 'none'}.get(job.get('workplaceType') or '', '')
            offers.append(_offer(board, job['text'], job['hostedUrl'], location,
                                 (job.get('descriptionPlain') or '') + ' ' + ' '.join(_text(l.get('content')) for l in job.get('lists') or []),
                                 categories.get('commitment'), remote, published))
    return offers


def _greenhouse(board, get):
    offers = []
    for job in get(f"https://boards-api.greenhouse.io/v1/boards/{board['slug']}/jobs?content=true").json().get('jobs', []):
        location = (job.get('location') or {}).get('name') or ''
        if _keep(job.get('title'), location):
            offers.append(_offer(board, job['title'], job['absolute_url'], location, _text(html.unescape(job.get('content') or '')),
                                 published=(job.get('updated_at') or '')[:10] or None))
    return offers


def _ashby(board, get):
    offers = []
    for job in get(f"https://api.ashbyhq.com/posting-api/job-board/{board['slug']}").json().get('jobs', []):
        places = [job.get('location') or ''] + [(item.get('location') or '') for item in job.get('secondaryLocations') or []]
        location = ', '.join(place for place in places if place)
        if job.get('isListed', True) and _keep(job.get('title'), location):
            remote = 'full' if job.get('isRemote') else {'Hybrid': 'partial', 'OnSite': 'none'}.get(job.get('workplaceType') or '', '')
            offers.append(_offer(board, job['title'], job.get('jobUrl') or job.get('applyUrl'), location, job.get('descriptionPlain') or '',
                                 job.get('employmentType'), remote, (job.get('publishedAt') or '')[:10] or None))
    return offers


def _smartrecruiters(board, get):
    offers = []
    listing, offset = [], 0
    while offset < 500:  # paged by 100; large employers list more than one page
        page = get(f"https://api.smartrecruiters.com/v1/companies/{board['slug']}/postings?limit=100&offset={offset}").json()
        listing += page.get('content', [])
        offset += 100
        if offset >= (page.get('totalFound') or 0):
            break
    for job in listing:
        place = job.get('location') or {}
        location = ', '.join(filter(None, [place.get('city'), place.get('country', '').upper() == 'FR' and 'France' or place.get('country')]))
        if not _keep(job.get('name'), location):
            continue
        detail = get(job['ref']).json()  # the posting itself holds the description
        sections = (detail.get('jobAd') or {}).get('sections') or {}
        text = ' '.join(_text((sections.get(key) or {}).get('text')) for key in ('companyDescription', 'jobDescription', 'qualifications'))
        url = detail.get('postingUrl') or f"https://jobs.smartrecruiters.com/{board['slug']}/{job['id']}"
        offers.append(_offer(board, job['name'], url, location, text, (job.get('typeOfEmployment') or {}).get('label'),
                             'full' if place.get('remote') else '', (job.get('releasedDate') or '')[:10] or None))
    return offers


def _workable(board, get):
    offers = []
    for job in get(f"https://apply.workable.com/api/v1/widget/accounts/{board['slug']}?details=true").json().get('jobs', []):
        location = ', '.join(filter(None, [job.get('city'), job.get('country')]))
        if _keep(job.get('title'), location):
            offers.append(_offer(board, job['title'], job.get('url') or job.get('shortlink'), location, _text(job.get('description')),
                                 job.get('employment_type'), 'full' if job.get('telecommuting') else '', (job.get('published_on') or '')[:10] or None))
    return offers


FETCHERS = {'lever': _lever, 'greenhouse': _greenhouse, 'ashby': _ashby, 'smartrecruiters': _smartrecruiters, 'workable': _workable}


def load_boards(path=BOARDS_PATH):
    try:
        boards = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return []
    return [board for board in boards if isinstance(board, dict) and board.get('ats') in FETCHERS and board.get('slug') and board.get('company')]


def scrape_company_boards(boards=None, get=None, workers=4):
    """All kept offers; a failing board is skipped and reported, never fatal for the scan."""
    boards = load_boards() if boards is None else boards
    session = requests.Session()

    def fetch(url):
        response = (get or session.get)(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        time.sleep(0.2)
        return response

    failed = []

    def one(board):
        try:
            return FETCHERS[board['ats']](board, fetch)
        except Exception as error:  # one board down must not cost the others
            print(f"  [Sites entreprises] {board['company']} : {type(error).__name__}")
            failed.append(board['company'])
            return []

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, boards))
    # Read by the scan: the offers of these companies are kept from the previous scan.
    scrape_company_boards.failed = sorted(failed)
    if boards and len(failed) == len(boards):
        raise RuntimeError('Aucun site carrière n’a répondu')
    seen, offers = set(), []
    for offer in (offer for result in results for offer in result):
        if offer['url'] and offer['url'] not in seen:
            seen.add(offer['url'])
            offers.append(offer)
    return offers
