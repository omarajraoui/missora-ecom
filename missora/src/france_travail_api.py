"""Offers from the official France Travail "Offres d'emploi v2" API (francetravail.io).

The public search pages are disallowed by robots.txt; this API is the sanctioned
access. It needs the application's FT_CLIENT_ID/FT_CLIENT_SECRET to be subscribed
to "Offres d'emploi v2" on francetravail.io. Until then the token is refused and
the source reports why instead of failing the scan.
"""
import re
import time
from datetime import datetime, timezone

import requests

SEARCH_URL = 'https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search'
PAGE = 150  # The API serves at most 150 results per request.
DELAY_SECONDS = 0.4  # Well under the documented rate limit of the API.


class NotSubscribed(RuntimeError):
    pass


def _experience_years(item):
    """'2 An(s)' or '24 Mois' to whole years; 'Débutant accepté' to 0; unknown to None."""
    if item.get('experienceExige') == 'D':
        return 0
    text = item.get('experienceLibelle') or ''
    match = re.search(r'(\d+)\s*(an|mois)', text, re.I)
    if not match:
        return None
    value = int(match.group(1))
    return value if match.group(2).lower().startswith('an') else round(value / 12)


def to_offer(item):
    company = item.get('entreprise') or {}
    place = item.get('lieuTravail') or {}
    kind = item.get('typeContrat') or ''
    contract = {'CDI': 'CDI', 'CDD': 'CDD', 'MIS': 'Intérim', 'LIB': 'Freelance'}.get(kind, item.get('typeContratLibelle') or kind)
    url = f"https://candidat.francetravail.fr/offres/recherche/detail/{item['id']}"
    published = item.get('dateCreation') or ''
    days_ago = None
    try:
        days_ago = (datetime.now(timezone.utc) - datetime.fromisoformat(published.replace('Z', '+00:00'))).days
    except ValueError:
        pass
    return {
        'title': item.get('intitule') or '', 'company': company.get('nom') or '',
        'description': item.get('description') or '', 'url': url, 'source_url': url, 'source': 'francetravail',
        'ft_id': item['id'], 'contract': contract,
        'location': re.sub(r'^\d{2,3}\s*-\s*', '', place.get('libelle') or ''),
        'remote': '', 'salary': (item.get('salaire') or {}).get('libelle') or '',
        'experience_min': _experience_years(item), 'skills_listed': [c.get('libelle') for c in item.get('competences') or [] if c.get('libelle')],
        'published_at': published[:10] or None, 'days_ago': days_ago,
        'fetched_at': datetime.now(timezone.utc).isoformat(), 'availability_status': 'unverified', 'language': 'fr',
    }


def scrape_france_travail(keywords=('react', 'java spring'), contracts=('CDI', 'LIB'), max_results=300, token=None, get=None):
    """Recent software offers for the keywords, published in the last 14 days."""
    from src.resolver import _ft_access_token
    token = token or _ft_access_token()
    if not token:
        raise NotSubscribed("France Travail : application non abonnée à l'API Offres d'emploi v2 (francetravail.io)")
    get = get or requests.get
    offers, seen = [], set()
    for keyword in keywords:
        for contract in contracts:
            start = 0
            while start < max_results:
                response = get(SEARCH_URL, timeout=20, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'},
                               params={'motsCles': keyword, 'typeContrat': contract, 'publieeDepuis': 14,
                                       'range': f'{start}-{start + PAGE - 1}'})
                if response.status_code == 204:
                    break
                response.raise_for_status()
                items = response.json().get('resultats') or []
                for item in items:
                    if item.get('id') and item['id'] not in seen:
                        seen.add(item['id'])
                        offers.append(to_offer(item))
                if len(items) < PAGE:
                    break
                start += PAGE
                time.sleep(DELAY_SECONDS)
    return offers
