"""Small, dated manual watchlist; each link must be rechecked after seven days."""

import json
from datetime import date
from pathlib import Path


def load_curated_offers(path=None, today=None):
    path = Path(path or Path(__file__).resolve().parents[1] / 'data' / 'curated_offers.json')
    today = today or date.today()
    if not path.exists():
        return []
    offers = []
    for item in json.loads(path.read_text(encoding='utf-8')):
        try:
            checked = date.fromisoformat(item['verified_at'])
            published = date.fromisoformat(item['published_at'])
        except (KeyError, ValueError):
            continue
        if not 0 <= (today - checked).days <= 7:
            continue
        offer = {key: value for key, value in item.items() if key not in ('verified_at', 'published_at')}
        offer['days_ago'] = max(0, (today - published).days)
        offer['source_note'] = f"Fiche consultée le {checked.isoformat()} ; ouverture à revérifier avant candidature."
        offers.append(offer)
    return offers
