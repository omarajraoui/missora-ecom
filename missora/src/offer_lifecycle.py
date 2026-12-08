"""Publication age and deduplication without altering application links."""
from datetime import datetime, timezone, timedelta
import re
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
from src.document_quality import normalized


def parse_date(value):
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).date()
    except (TypeError, ValueError):
        return None


def refresh_age(offer, scan_date=None, today=None):
    today = today or datetime.now(timezone.utc).date()
    published = parse_date(offer.get('published_at'))
    if not published and scan_date and isinstance(offer.get('days_ago'), (int, float)) and offer['days_ago'] < 99:
        scanned = parse_date(scan_date)
        if scanned:
            published = scanned - timedelta(days=offer['days_ago'])
            offer['published_at'] = published.isoformat()
    offer['days_ago'] = max(0, (today - published).days) if published else offer.get('days_ago', 99)
    expiry = parse_date(offer.get('valid_through'))
    if expiry and expiry < today:
        offer['availability_status'] = 'expired'
    return offer


def canonical_url(url):
    parts = urlsplit(url or '')
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid')]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip('/'), urlencode(query), ''))


def deduplicate(offers):
    result, urls, identities = [], {}, {}
    def words(value):
        return re.sub(r'\W+', ' ', normalized(value)).strip()
    # An original publisher wins over its repost, independently of thread completion order.
    ordered = sorted(offers, key=lambda o: (o.get('source') != 'freelancerepublik', -len(o.get('description') or '')))
    for offer in ordered:
        url = canonical_url(offer.get('url'))
        company = words(offer.get('company', ''))
        if 'freelancerepublik' in company.replace(' ', ''):
            company = 'freelancerepublik'
        title = words(re.sub(r'\(?\b[HF]\s*[/\-]\s*[HF]\b\)?', '', offer.get('title', ''), flags=re.I))
        location = words(offer.get('location', ''))
        for city in ('saint ouen', 'saint denis', 'paris', 'lyon', 'lille', 'nantes', 'marseille', 'toulouse'):
            if re.search(r'\b' + city + r'\b', location):
                location = city
                break
        key = (title, company, location)
        duplicate = urls.get(url) if url else None
        if duplicate is None and company and company not in ('client non communique', 'entreprise', 'client non identifie'):
            duplicate = identities.get(key)
        if duplicate is not None:
            links = duplicate.setdefault('source_links', [])
            link = {'source': offer.get('source'), 'url': offer.get('source_url') or offer.get('url')}
            if link not in links:
                links.append(link)
            continue
        result.append(offer)
        if url:
            urls[url] = offer
        identities[key] = offer
    return result


# The source keys of offers, by the names the scan reports its sources with.
SOURCE_KEYS = {'Free-Work': 'freework', 'FreelanceRepublik': 'freelancerepublik', 'Himalayas': 'himalayas',
               'Remotive': 'remotive', 'France Travail': 'francetravail', 'Sites entreprises': 'company'}


def carry_over(previous_offers, offers, source_status, now, max_age_days=7):
    """Offers of a source that failed this time stay listed, as last seen, for up to a week.

    A rate limit or an outage of one board must not empty the list of offers it gave yesterday."""
    failed = {SOURCE_KEYS.get(name, name) for name, status in (source_status or {}).items() if status.get('status') == 'error'}
    # Partial failure: only the boards that did not answer (company names) keep their previous offers.
    partly = {SOURCE_KEYS.get(name, name): set(status.get('failed') or []) for name, status in (source_status or {}).items()
              if status.get('status') == 'partial'}
    known = {offer.get('url') for offer in offers}
    limit = datetime.fromisoformat(now) - timedelta(days=max_age_days)
    kept = []
    for offer in previous_offers or []:
        lost = offer.get('source') in failed or offer.get('company') in partly.get(offer.get('source'), ())
        if not lost or offer.get('url') in known:
            continue
        try:
            recent = datetime.fromisoformat(offer.get('last_seen_at') or '').replace(tzinfo=None) >= limit.replace(tzinfo=None)
        except ValueError:
            continue
        if recent:
            kept.append({**offer, 'carried_over': True})
    return offers + kept


def requalify(offers, data_dir):
    """Runs the qualification again in place, with the profile and search of the data directory."""
    import os
    from src.generator import load_truth
    from src.opportunity_fit import qualify_offer, offer_order_key
    from src.search_profile import load_search_profile
    if not os.path.exists(os.path.join(data_dir, 'truth.json')):
        return offers
    truth, search = load_truth(data_dir), load_search_profile(data_dir)
    for offer in offers:
        qualify_offer(offer, truth, search)
    offers.sort(key=offer_order_key)
    return offers
