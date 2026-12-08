"""Contract wording shared by the lightweight CV, letter and message pipelines."""
import re
from src.document_quality import normalized


def is_salaried(offer):
    contract = str(offer.get('contract') or offer.get('contract_type') or '')
    text = normalized(contract or str(offer.get('title') or ''))
    if re.search(r'\b(freelance|independant|contractor)\b', text):
        return False
    return bool(re.search(r'\b(cdi|cdd|stage|alternance|interim|salarie\w*|permanent|employee|full[ -]?time|part[ -]?time)\b', text))


def contract_prose_issues(text, offer):
    if is_salaried(offer) and re.search(
            r'\b(?:missions?\s+(?:en\s+)?freelances?|candidature\s+freelance|freelance\s+(?:assignment|application)|'
            r'tjm|daily\s+rate|day\s+rate|budget\s+journalier|tarif\s+journalier|taux\s+journalier)\b', normalized(text)):
        return ['Vocabulaire freelance ou tarif journalier incompatible avec un poste salarié']
    return []
