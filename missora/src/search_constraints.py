"""Optional search-only criteria. Unknown conditions are questions, not invented facts."""
from datetime import date
import re
from src.document_quality import normalized


def preference_gaps(offer, search):
    gaps = []
    text = normalized(offer.get('description') or '')
    available = search.get('available_from')
    if available:
        start = offer.get('start_date')
        if not start:
            match = re.search(r'(?:demarrage|date de debut|start date)\s*:\s*(\d{2})/(\d{2})/(\d{4})', text)
            if match:
                start = '-'.join((match[3], match[2], match[1]))
        try:
            if start and date.fromisoformat(str(start)[:10]) < date.fromisoformat(available):
                gaps.append('Démarrage annoncé avant ta disponibilité : date à confirmer')
        except ValueError:
            pass
    minimum = search.get('min_annual_salary')
    if minimum and str(offer.get('contract', '')).lower() not in ('freelance', 'contractor'):
        salary = normalized(str(offer.get('salary') or ''))
        # Require an explicit annual euro unit. Never convert daily or foreign amounts.
        match = re.search(r'(\d[\d\s]{1,6})(?:\s*[-–]\s*(\d[\d\s]{1,6}))?\s*(?:€|euros?|eur)\s*(?:/\s*an|par an|annuel)', salary)
        if match:
            low = int(re.sub(r'\s', '', match[1]))
            high = int(re.sub(r'\s', '', match[2])) if match[2] else low
            if high < minimum:
                gaps.append('Salaire annuel annoncé sous ton minimum')
            elif low < minimum:
                gaps.append('Fourchette de salaire à négocier pour atteindre ton minimum')
    languages = [normalized(item) for item in search.get('working_languages') or []]
    if languages:
        for label, variants in [('Anglais', ('anglais', 'english')), ('Français', ('francais', 'french')),
                                ('Allemand', ('allemand', 'german')), ('Espagnol', ('espagnol', 'spanish'))]:
            pattern = r'\b(?:' + '|'.join(variants) + r')\b[^.!?\n]{0,35}\b(?:obligatoire|exige|imperatif|required|mandatory)\b'
            if re.search(pattern, text) and not any(variant in languages for variant in variants):
                gaps.append(f'{label} demandé : langue de travail à confirmer')
    return gaps
