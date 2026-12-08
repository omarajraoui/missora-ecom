"""Use reviewed profile translations rather than asking a model to rewrite evidence."""
import copy
from html import unescape
import re


def offer_language(offer):
    explicit = re.split(r'[-_]', str(offer.get('language') or '').strip().lower(), maxsplit=1)[0]
    if explicit in ('fr', 'french', 'français', 'francais'):
        return 'fr'
    if explicit in ('en', 'english', 'anglais'):
        return 'en'
    title = str(offer.get('title') or '').lower()
    description = unescape(re.sub(r'<[^>]+>', ' ', str(offer.get('description') or ''))).lower()
    for sample in (description, title):
        english = len(re.findall(r'\b(the|and|with|our|you|we|your|for|looking|requirements|skills|experience|will|are)\b', sample))
        french = len(re.findall(r'\b(le|la|les|des|une|avec|pour|vous|nous|votre|recherchons|compétences|expérience|sera|missions)\b', sample))
        if english > french and english >= 2:
            return 'en'
        if french > english:
            return 'fr'
        if english >= 2:
            return 'fr'
    if re.search(r'\b(developer|engineer|software)\b', title) and not re.search(r'\b(développeur|ingénieur|alternance|poste|mission)\b', title):
        return 'en'
    return 'fr'


def document_language(offer, instruction=''):
    override = offer.get('document_language')
    if override in ('fr', 'en'):
        return override
    if re.search(r'\b(en fran[cç]ais|in french)\b', instruction, re.I):
        return 'fr'
    if re.search(r'\b(en anglais|in english)\b', instruction, re.I):
        return 'en'
    return offer_language(offer)


def localize_truth(truth, language):
    result = copy.deepcopy(truth)
    if language != 'en':
        return result
    en = truth.get('translations', {}).get('en')
    if not en:
        raise RuntimeError('Traduction anglaise du profil absente : ajouter une traduction validée avant de générer en anglais.')
    result['profile'].update(en.get('profile', {}))
    result['summaries'].update(en.get('summaries', {}))
    result['skills'].update(en.get('skills', {}))
    months = dict(zip(('Janvier','Février','Mars','Avril','Mai','Juin','Juillet','Août','Septembre','Octobre','Novembre','Décembre'),
                      ('January','February','March','April','May','June','July','August','September','October','November','December')))
    for exp in result['experiences']:
        translated = en.get('experiences', {}).get(exp['id'])
        if not translated:
            raise RuntimeError(f"Traduction anglaise manquante : {exp['id']}")
        exp.update(translated)
        for field in ('date_start', 'date_end'):
            for fr, english in months.items():
                exp[field] = exp.get(field, '').replace(fr, english)
        exp['location'] = exp.get('location', '').replace('Maroc', 'Morocco')
    for edu in result.get('education', []):
        edu.update(en.get('education', {}).get(edu['id'], {}))
        edu['memoir'] = None
        edu['location'] = edu.get('location', '').replace('Maroc', 'Morocco')
    return result
