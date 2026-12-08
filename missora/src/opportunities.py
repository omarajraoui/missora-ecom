"""Normalize offer facts and rank practical freelance opportunities.

Unknown remote arrangements and cross-border eligibility stay unconfirmed.
"""
import re
import unicodedata
from html import unescape


def plain(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value or '').lower())
                   if not unicodedata.combining(c))


def prepare_opportunity(offer):
    for key in ('title', 'company', 'description', 'location'):
        if isinstance(offer.get(key), str):
            offer[key] = unescape(offer[key])
    text = plain(f"{offer.get('title', '')} {offer.get('description', '')}")
    contract = plain(offer.get('contract'))
    freelance = bool(re.search(r'\b(freelance|independant|independent|self.employed|b2b)\b', contract))
    # A permanent role mentioning a freelance colleague is still permanent.
    if not contract or contract in ('contract', 'other'):
        freelance = bool(re.search(r'\b(freelance|independant|independent|b2b)\b', plain(offer.get('title'))))
    if freelance:
        offer['contract'] = 'Freelance'
    remote = plain(offer.get('remote'))
    if remote not in ('full', 'partial', 'punctual', 'none'):
        if re.search(r'\b(hybride?|partiel|partial)\b|[1-4]\s*(?:jours?|days?)\s*(?:de\s*)?(?:teletravail|remote)', text):
            remote = 'partial'
        elif re.search(r'full[ -]?remote|fully remote|100\s*%\s*(?:remote|teletravail)|teletravail\s*(?:integral|complet|a 100\s*%)', text):
            remote = 'full'
        elif re.search(r'\b(presentiel|on.site)\b|pas de teletravail|no remote', text):
            remote = 'none'
        else:
            remote = ''
    offer['remote'] = remote
    location = plain(offer.get('location'))
    accessible = any(city in location for city in ('paris', 'ile-de-france', 'ile de france', 'lyon', 'lille', 'villeneuve d ascq', "villeneuve-d'ascq"))
    offer['opportunity_priority'] = (40 if freelance else 0) + (30 if remote == 'full' else 0) + (10 if accessible else 0)
    offer['opportunity_reasons'] = (["Freelance"] if freelance else []) + (["Full remote"] if remote == 'full' else []) + (["Hebergement possible : Paris / Lyon / Lille"] if accessible else [])
    return offer
