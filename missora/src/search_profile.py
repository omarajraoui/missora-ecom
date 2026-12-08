"""What a person is looking for, kept apart from the facts of their CV.

truth.json holds what may be written on a CV. This profile only steers search and ranking, so a skill
declared here is never added to a generated document.
"""
import json
import re
from pathlib import Path

from src.cv_reader import years_of_experience

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / 'data'
CONTRACT_TYPES = ('freelance', 'cdi', 'cdd', 'stage', 'alternance', 'interim')
EMPTY_PROFILE = {
    'domain': 'general',
    'roles': [],
    'experience_years': None,
    'mastered': [],
    'notions': [],
    'title_keywords': [],
    'preferred_cities': [],
    'min_daily_rate': None,
    'min_daily_rate_outside_paris': None,  # floor for missions outside the preferred cities
    'target_daily_rate': None,
    'focus_stacks': [],  # favoured stacks, first one ranked first
    'focus_max_experience': None,
    'freework_skills': [],
    'target_titles': [],
    'excluded_titles': [],
    'blocked_levels': [],
    'training_keywords': [],
    'accepted_cities': [],
    'accept_remote': True,
    'contract_types': ['cdi', 'cdd', 'freelance'],
    'gap_terms': [],
    'require_skill_match': False,
    'central_terms': [],
    'specialist_signals': [],
    'mobility': False, 'available_from': None, 'min_annual_salary': None,
    'preferred_sectors': [], 'excluded_keywords': [], 'working_languages': [],
}
# Rules of the software job market. Only profiles with "domain": "software" use them.
SOFTWARE_RULES = {
    'domain': 'software',
    'experience_years': 3,
    'target_titles': ['developer', 'developpeur', 'developpeuse', 'engineer', 'ingenieur', 'devops', 'devsecops', 'sre', 'site reliability', 'sysops', 'integrateur', 'fullstack', 'full stack', 'full-stack',
                      'backend', 'frontend', 'software', 'automation', 'automatisation'],
    'excluded_titles': ['helpdesk', 'support', 'technicien', 'formateur', 'trainer', 'researcher', 'chercheur', 'data scientist', 'data analyst',
                        'analytics engineer', 'product manager', 'chef de projet', 'commercial', 'sales', 'designer', 'recruteur', 'recruiter',
                        'mathematics expert', 'qa analyst', 'qa engineer', 'qa automation engineer', 'content editor', 'survey scripter', 'oracle',
                        'sharepoint', 'machine learning engineer', 'nlp engineer', 'natural language processing', 'applied scientist', 'puzzle solver',
                        'avant-vente', 'ingenieur financier', 'quant developer', 'commando', 'ai trainer', 'game developer', 'game engine', '3d engine'],
    'always_excluded_titles': ['ai trainer', 'game developer', 'game engine', '3d engine'],
    'blocked_levels': ['senior', 'sr', 'lead', 'principal', 'staff', 'architecte', 'architect', 'expert', 'manager', 'directeur', 'responsable'],
    'training_keywords': ['devops', 'cloud', 'kubernetes', 'docker', 'terraform', 'java', 'python', 'react', 'developpement', 'web', 'ia', 'llm'],
    'accepted_cities': ['paris', 'ile-de-france', 'saint-ouen', 'saint-denis', 'boulogne', 'nanterre', 'courbevoie', 'levallois', 'issy-les-moulineaux',
                        'puteaux', 'neuilly-sur-seine', 'montrouge', 'bry-sur-marne', 'lyon', 'lille', "villeneuve-d'ascq",
                        "val-d'oise", 'essonne', 'yvelines', 'hauts-de-seine', 'seine-saint-denis', 'val-de-marne', 'seine-et-marne'],
    'contract_types': ['freelance'],
    'gap_terms': ['angular', 'c#', '.net', 'php', 'symfony', 'kotlin', 'swift', 'rust', 'cobol', 'sap', 'talend', 'power bi', 'dbt', 'blockchain', 'gcp',
                  'aws', 'azure', 'django', 'ruby', 'rails', 'wordpress', 'oracle', 'sharepoint', 'celery', 'next.js', 'react native', 'pytorch',
                  'hugging face', 'langgraph', 'mlflow', 'dataiku', 'databricks', 'bigquery', 'node.js', 'nodejs', 'golang', 'go', 'c++', 'checkmarx'],
    'require_skill_match': True,
    # A tool at the heart of the job, not just listed: shared keywords cannot make up for it.
    'central_terms': ['shopify', 'playwright', 'cypress', 'selenium', 'awx', 'salesforce', 'sap', 'servicenow', 'magento', 'wordpress', 'drupal', 'angular',
                      'vue.js', 'vuejs', '.net', 'php', 'symfony', 'c#', 'c++', 'golang', 'ruby', 'hadoop', 'spark'],
    # Wording of a specialist post, which a mention of the same tools on a CV does not cover.
    'specialist_signals': ['referent technique', 'referente technique', 'referent(e) technique', 'referent sur', 'expert securite', 'hardening', 'durcir', 'administration ocp'],
}
_STOP_WORDS = {'de', 'du', 'des', 'la', 'le', 'les', 'en', 'et', 'd', 'l', 'a', 'h', 'f', 'hf', 'chez'}


def load_search_profile(data_dir=None):
    path = Path(data_dir or DEFAULT_DATA_DIR) / 'search_profile.json'
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    rules = SOFTWARE_RULES if saved.get('domain') == 'software' else {}
    return {**EMPTY_PROFILE, **rules, **saved}


def _clean_list(values, limit=40):
    seen, cleaned = set(), []
    for value in values if isinstance(values, list) else []:
        text = str(value).strip()[:80]
        if text and text.lower() not in seen:
            seen.add(text.lower())
            cleaned.append(text)
    return cleaned[:limit]


def _title_variants(role):
    words = [word for word in re.split(r"[\s/,()]+", role.lower()) if word]
    variants = [" ".join(words)]
    meaningful = [word for word in words if word not in _STOP_WORDS]
    # "Chef de projet digital" must also find "Chef de projet web".
    if len(words) >= 3:
        variants.append(" ".join(words[:-1]))
    if len(meaningful) == 1:
        variants.append(meaningful[0])
    return variants


def build_search_profile(answers, existing=None):
    """Turns the answers of a person into their profile. Rules of an existing profile are kept."""
    existing = existing or {}
    roles = _clean_list(answers.get('roles'))
    from src.document_quality import normalized, contains, TECHNOLOGIES
    choices = ' '.join(roles + _clean_list(answers.get('mastered'), 60) + _clean_list(answers.get('notions'), 60))
    software = bool(re.search(r'\b(developpeu\w*|developer|devops|devsecops|sre|software|full.?stack|back.?end|front.?end|informatique)\b', normalized(choices)))
    software = software or any(contains(choices, tech) for tech in TECHNOLOGIES if tech not in ('C', 'Shell'))
    software = software or any(skill.lower() in ('c', 'c++', 'c#', 'sql', 'html', 'css')
                               for skill in _clean_list(answers.get('mastered'), 60) + _clean_list(answers.get('notions'), 60))
    cities = _clean_list(answers.get('cities'))
    contracts = [item for item in _clean_list(answers.get('contract_types')) if item in CONTRACT_TYPES] or ['cdi']
    years = answers.get('experience_years')
    years = int(years) if isinstance(years, (int, float)) or (isinstance(years, str) and years.isdigit()) else None
    rate = answers.get('min_daily_rate')
    rate = int(rate) if isinstance(rate, (int, float)) or (isinstance(rate, str) and rate.isdigit()) else None
    if rate is not None and rate <= 0:
        rate = None
    profile = {
        **EMPTY_PROFILE,
        **existing,
        'domain': existing.get('domain') if existing.get('domain') not in (None, 'general') else ('software' if software else 'general'),
        'roles': roles,
        'experience_years': years if years is None or years >= 0 else None,
        'mastered': _clean_list(answers.get('mastered'), 60),
        'notions': _clean_list(answers.get('notions'), 60),
        'preferred_cities': cities,
        'accept_remote': bool(answers.get('accept_remote', True)),
        'contract_types': contracts,
        'min_daily_rate': rate,
    }
    from datetime import date
    available = answers.get('available_from')
    try:
        available = date.fromisoformat(available).isoformat() if available else None
    except (ValueError, TypeError):
        raise ValueError('La disponibilité doit être une date valide.')
    annual = answers.get('min_annual_salary')
    if annual not in (None, ''):
        try:
            annual = int(annual)
        except (ValueError, TypeError):
            raise ValueError('Indique un salaire annuel valide.')
        if not 0 <= annual <= 1000000:
            raise ValueError('Indique un salaire annuel entre 0 et 1 000 000 €.')
    else:
        annual = None
    profile.update(mobility=bool(answers.get('mobility', existing.get('mobility', False))),
                   available_from=available, min_annual_salary=annual,
                   preferred_sectors=_clean_list(answers.get('preferred_sectors'), 10),
                   excluded_keywords=_clean_list(answers.get('excluded_keywords'), 20),
                   working_languages=_clean_list(answers.get('working_languages'), 10))
    # A software profile keeps its rules (titles, levels, cities). Other professions come from the answers.
    if profile['domain'] == 'software' and existing.get('domain') == 'software':
        profile['title_keywords'] = existing.get('title_keywords') or roles
        return profile
    target = []
    for role in roles:
        target.extend(_title_variants(role))
    profile.update(target_titles=list(dict.fromkeys(target)), title_keywords=roles, accepted_cities=cities,
                   blocked_levels=['senior', 'lead', 'principal', 'directeur', 'directrice'] if years is not None and years < 5 else [],
                   excluded_titles=[], gap_terms=[], training_keywords=[], require_skill_match=False, freework_skills=[])
    return profile


def preferences_from_profile(profile, truth=None):
    """Writes the same choices in the format the job board search reads."""
    labels = {'freelance': 'Freelance', 'cdi': 'CDI', 'cdd': 'CDD', 'stage': 'Stage', 'alternance': 'Alternance', 'interim': 'Interim'}
    return {
        'current_title': ((truth or {}).get('profile') or {}).get('current_title', ''),
        'titles_target': profile['roles'],
        'skills_core': profile['mastered'][:15],
        'skills_secondary': profile['notions'][:15],
        'skills_exclude': [],
        'keywords_exclude': [],
        'experience_max': profile['experience_years'],
        'seniority_block': bool(profile['blocked_levels']),
        'cities': profile['preferred_cities'],
        'contracts': [labels[item] for item in profile['contract_types'] if item in labels],
    }


def answers_from_profile(profile):
    return {key: profile.get(key) for key in ('roles', 'mastered', 'notions', 'experience_years', 'contract_types', 'accept_remote', 'min_daily_rate', 'mobility', 'available_from', 'min_annual_salary', 'preferred_sectors', 'excluded_keywords', 'working_languages')} | {'cities': profile.get('preferred_cities') or []}


def suggest_answers(truth):
    """First answers read from a CV. The person corrects them instead of filling a form."""
    truth = truth or {}
    profile = truth.get('profile') or {}
    experiences = truth.get('experiences') or []
    roles = [profile.get('current_title') or '']
    roles += [(item.get('titles') or {}).get('tech') or '' for item in experiences[:3]]
    skills = []
    for group in (truth.get('skills') or {}).values():
        for value in (group or {}).values() if isinstance(group, dict) else []:
            skills.extend(re.split(r"\s*,\s*", str(value)))
    for item in experiences:
        skills.extend(item.get('stack') or [])
    city = re.split(r",", profile.get('location') or '')[0].strip()
    return {
        'roles': _clean_list(roles, 3),
        'mastered': _clean_list(skills, 25),
        'notions': [],
        'working_languages': [item.get('lang', '') for item in profile.get('languages', []) if item.get('lang')],
        'experience_years': years_of_experience([(item.get('date_start'), item.get('date_end') or 'present') for item in experiences]),
        'contract_types': ['cdi'],
        'cities': [city] if city else [],
        'accept_remote': True,
        'min_daily_rate': None,
    }
