"""Conservative checks for application drafts; these do not prove semantic truth."""
import json
import re
import unicodedata
from functools import lru_cache


def normalized(text):
    return _normalized(str(text))


# Offer descriptions are normalized thousands of times per page load: remember the last ones.
@lru_cache(maxsize=8192)
def _normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))


TECHNOLOGIES = ('C', 'Shell', 'Java', 'JavaScript', 'Spring Boot', 'Python', 'React', 'TypeScript',
                'GraphQL', 'Docker', 'Kubernetes', 'OpenShift', 'GitLab', 'Terraform',
                'Ansible', 'Prometheus', 'Grafana', 'PostgreSQL', 'MySQL', 'MongoDB',
                'n8n', 'RAG', 'LLM', 'AWS', 'Azure', 'GCP', 'Kafka', 'Django', 'FastAPI',
                'Angular', 'Vue', 'Rust', 'PyTorch', 'Hugging Face', 'TensorFlow', 'LangChain', 'PageIndex')


def contains(text, term):
    needle, haystack = normalized(term), normalized(text)
    # A plain substring test rules out most pairs before the slower whole-word search.
    return needle in haystack and bool(re.search(r'(?<!\w)' + re.escape(needle) + r'(?!\w)', haystack))


def prose_issues(text, truth, check_numbers=True, allow_salaried=False):
    issues = []
    # Only professional evidence whitelists technologies; an offer is never evidence.
    evidence = json.dumps({'experiences': truth.get('experiences', []),
                           'skills': truth.get('skills', {})}, ensure_ascii=False)
    unsupported = [tech for tech in TECHNOLOGIES if contains(text, tech) and not contains(evidence, tech)]
    if unsupported:
        issues.append('Technologies non attestées : ' + ', '.join(unsupported))
    if check_numbers:
        facts = json.dumps(truth, ensure_ascii=False)
        numbers = set(re.findall(r'\b\d+(?:[.,]\d+)?\b', text))
        unsupported_numbers = numbers - set(re.findall(r'\b\d+(?:[.,]\d+)?\b', facts))
        if unsupported_numbers:
            issues.append('Nombres non justifiés : ' + ', '.join(sorted(unsupported_numbers)))
    if re.search(r'\b\d+\s*(?:ans?|years?)\s*(?:(?:d[’\x27])?experience|of experience)', normalized(text)):
        issues.append("Nombre d'années d'expérience à supprimer")
    if (re.search(r'depot de bilan|bankruptcy', normalized(text))
            or (not allow_salaried and re.search(r'\b(?:CDI|CDD)\b|permanent (?:role|position)', normalized(text), re.I))):
        issues.append('Mention salariale ou motif de départ non autorisé')
    if re.search(r'\b(?:expert(?:e|s)?|expertise|specialiste|senior|maitris(?:e|er|ant|ons))\b', normalized(text)):
        issues.append('Niveau d’expertise non attesté dans le profil')
    if re.search(r'\[(?:entreprise|poste|company|position|nom)[^\]]*\]|<<[^>]+>>|\b(?:TODO|TBD|lorem ipsum)\b', text, re.I):
        issues.append('Placeholder non résolu')
    return issues


def unprovided_candidate_claims(text):
    """Model prose must leave personal commitments to the preference-driven templates."""
    if re.search(r'\bdisponible\b|\bma disponibilite\b|\bi am available\b|\bmy availability\b|'
                 r'\bmobile (?:a|en|dans|sur)\b|\bma mobilite\b|\b(?:i can|i am willing to) (?:relocate|work on site)\b', normalized(text)):
        return ['Disponibilité ou mobilité non fournie parmi les faits du modèle']
    return []


def select_bullets(exp, offer, count):
    """Rank verbatim, approved evidence without an LLM call."""
    pool = exp.get('bullets_pool', {}).get('tech', [])
    requested = [tech for tech in TECHNOLOGIES
                 if contains(f"{offer.get('title', '')} {offer.get('description', '')}", tech)]
    ranked = sorted(enumerate(pool), key=lambda item: (
        -sum(2 if contains(offer.get('title', ''), tech) else 1
             for tech in requested if contains(item[1], tech)), item[0]))
    return [bullet for _, bullet in ranked[:count]]


def experience_bullet_count(truth, index, light=False):
    """The profile is ordered by recency; document preferences may tune its layout."""
    counts = (truth.get('document_preferences', {}).get('light_bullet_counts') if light else None) or (4, 4, 3, 2)
    count = counts[index] if index < len(counts) else 2
    return count if isinstance(count, int) and not isinstance(count, bool) and 1 <= count <= 10 else 2


def assess_draft(inspo, truth):
    from src.employment import is_salaried, contract_prose_issues
    offer = inspo.get('offer') or inspo['analysis']
    salaried = is_salaried(offer)
    issues = prose_issues(inspo['analysis']['adapted_summary'], truth, allow_salaried=salaried)
    issues += prose_issues(inspo['letter']['body'], truth, allow_salaried=salaried)
    issues += contract_prose_issues(inspo['analysis']['adapted_summary'] + ' ' + inspo['letter']['body'], offer)
    approved = {e['id']: e['bullets_pool']['tech'] for e in truth['experiences']}
    for exp in inspo['adapted_bullets']['experiences']:
        if any(b not in approved.get(exp['id'], []) for b in exp['bullets']):
            issues.append(f"Réalisation non attestée : {exp['id']}")
    return {'status': 'review_required' if issues or inspo.get('_validation_warnings') else 'automated_checks_passed',
            'issues': list(dict.fromkeys(issues)),
            'checks': ['Réalisations issues du profil validé', 'Dates rendues depuis le profil',
                       'Technologies connues comparées au profil', 'Absence de placeholders connus'],
            'limitations': 'Contrôles automatiques partiels : relire les affirmations, la pertinence et les PDF avant envoi.'}


def assess_pdf(pdf_path, kind):
    from pathlib import Path
    log_path = Path(pdf_path).with_suffix('.log')
    log = log_path.read_text(errors='replace')
    output = re.search(r'Output written on[\s\S]*?\((\d+) pages?,', log)
    pages = int(output.group(1)) if output else None
    overflows = re.findall(r'Overfull \\[hv]box[^\n]*', log)
    issues = []
    if pages is None:
        issues.append('Nombre de pages non vérifié')
    elif pages > (1 if kind == 'letter' else 2):
        issues.append(f'{pages} pages : mise en page à revoir')
    if overflows:
        issues.append(f'{len(overflows)} débordement(s) LaTeX à vérifier')
    return {'pages': pages, 'issues': issues, 'overflows': overflows,
            'status': 'review_required' if issues else 'automated_checks_passed'}
