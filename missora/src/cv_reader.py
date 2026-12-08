"""Reads a CV with plain rules, for any profession. No AI, no network, no cost.

The result has the truth.json shape and is meant to be checked by the person: when a fact is not
clearly in the text it stays empty rather than guessed.
"""
import re
import unicodedata
from datetime import date

_MONTHS = {
    'janvier': 1, 'janv': 1, 'jan': 1, 'january': 1, 'fevrier': 2, 'fevr': 2, 'fev': 2, 'february': 2, 'feb': 2,
    'mars': 3, 'march': 3, 'mar': 3, 'avril': 4, 'avr': 4, 'april': 4, 'apr': 4, 'mai': 5, 'may': 5,
    'juin': 6, 'june': 6, 'jun': 6, 'juillet': 7, 'juil': 7, 'july': 7, 'jul': 7, 'aout': 8, 'august': 8, 'aug': 8,
    'septembre': 9, 'sept': 9, 'sep': 9, 'september': 9, 'octobre': 10, 'oct': 10, 'october': 10,
    'novembre': 11, 'nov': 11, 'november': 11, 'decembre': 12, 'dec': 12, 'december': 12,
}
_MONTH = r"(?:" + "|".join(sorted([*_MONTHS, 'février', 'févr', 'fév', 'août', 'décembre', 'déc'], key=len, reverse=True)) + r")\.?"
_POINT = r"(?:(?:" + _MONTH + r"\s+)?(?:19|20)\d{2}|\d{1,2}[/.-](?:19|20)\d{2})"
_NOW = r"(?:aujourd.?hui|pr[eé]sent|actuel(?:lement)?|en cours|ce jour|now|current|today)"
_RANGE = re.compile(r"(?:de(?:puis)?\s+|from\s+|since\s+)?(" + _POINT + r")\s*(?:-|–|—|a|au|à|to|>|/)\s*(" + _POINT + r"|" + _NOW + r")", re.I)
_SINCE = re.compile(r"\b(?:depuis|since)\s+(" + _POINT + r")", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<![\d])(?:(?:\+|00)\d{1,3}[\s.-]?(?:\(0\)[\s.-]?)?\d(?:[\s.-]?\d){6,12}|0\d(?:[\s.-]?\d{2}){4})(?![\d])")
_LINKEDIN = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[\w%-]+", re.I)
_GITHUB = re.compile(r"(?:https?://)?github\.com/[\w-]+", re.I)
_POSTCODE = re.compile(r"\b\d{5}\s+([A-ZÀ-Ÿ][\w'À-ÿ-]+(?:[ -][A-ZÀ-Ÿ][\w'À-ÿ-]+)*)")
_CITIES = ("Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Lille", "Nantes", "Strasbourg", "Nice", "Rennes",
           "Montpellier", "Grenoble", "Dijon", "Angers", "Reims", "Tours", "Rouen", "Toulon", "Metz", "Nancy",
           "Clermont-Ferrand", "Caen", "Orléans", "Le Havre", "Saint-Étienne", "Brest", "Limoges", "Amiens", "Annecy")
_SECTIONS = {
    'experience': ("experience", "experiences", "experiences professionnelles", "experience professionnelle",
                   "parcours professionnel", "emplois", "professional experience", "work experience", "employment"),
    'education': ("formation", "formations", "education", "diplomes", "etudes", "parcours academique", "cursus"),
    'skills': ("competences", "competences techniques", "competences cles", "savoir faire", "skills", "technical skills",
               "outils", "technologies", "logiciels", "informatique"),
    'languages': ("langues", "languages", "langue"),
    'certifications': ("certifications", "certification", "certificats", "habilitations", "permis"),
    'other': ("centres d interet", "loisirs", "interets", "hobbies", "interests", "references", "projets", "projects",
              "profil", "a propos", "resume", "summary", "objectif", "contact", "benevolat", "publications"),
}
_LANGUAGE_NAMES = ("français", "francais", "anglais", "english", "french", "espagnol", "spanish", "allemand", "german",
                   "italien", "italian", "arabe", "arabic", "portugais", "portuguese", "chinois", "chinese", "mandarin",
                   "russe", "russian", "néerlandais", "dutch", "japonais", "japanese", "turc", "polonais", "roumain")
_LEVEL = re.compile(r"\b(natif|native|maternel\w*|bilingue|courant\w*|fluent|professionnel\w*|interm[eé]diaire|d[eé]butant|notions?|scolaire|[abc][12]|toeic\s*\d*|toefl\s*\d*|ielts\s*[\d.]*)\b", re.I)
_BULLET = re.compile(r"^\s*[•·▪▸►◦‣*–—-]\s*")
_SPLIT_SKILLS = re.compile(r"[,;•·|▪/]|\s{2,}")
# A wide, profession neutral list: anything else is still read from the "Compétences" section.
_KNOWN_SKILLS = (
    "Excel", "Word", "PowerPoint", "Outlook", "Google Sheets", "Power BI", "Tableau", "SAP", "Salesforce", "HubSpot", "Sage", "Cegid",
    "Comptabilité", "Paie", "Fiscalité", "Audit", "Contrôle de gestion", "Trésorerie", "Bilan", "Facturation", "Recouvrement",
    "Recrutement", "Gestion de projet", "Agile", "Scrum", "Prince2", "Lean", "Six Sigma", "Management", "Négociation", "Prospection",
    "Relation client", "Service client", "Marketing digital", "SEO", "SEA", "Google Analytics", "Community management", "Rédaction", "Photoshop",
    "Illustrator", "InDesign", "Figma", "AutoCAD", "SolidWorks", "Revit", "Logistique", "Supply chain", "Achats", "Soins infirmiers", "Pharmacie",
    "Droit social", "Droit des affaires", "Pédagogie", "Java", "Spring Boot", "Python", "JavaScript", "TypeScript", "React", "Angular",
    "Vue.js", "Node.js", "PHP", "Symfony", "C#", ".NET", "C++", "SQL", "PostgreSQL", "MySQL", "MongoDB", "Docker", "Kubernetes", "Terraform",
    "Ansible", "GitLab", "Git", "AWS", "Azure", "GCP", "Linux", "Django", "Jira",
)


def _plain(text):
    text = unicodedata.normalize('NFKD', str(text or '').lower())
    return ''.join(c for c in text if not unicodedata.combining(c))


def _point(value, is_end=False):
    """Returns (year, month) for a date written in a CV, or None."""
    plain = _plain(value).strip()
    numeric = re.fullmatch(r"(\d{1,2})[/.-]((?:19|20)\d{2})", plain)
    if numeric:
        return int(numeric.group(2)), max(1, min(int(numeric.group(1)), 12))
    year = re.search(r"(?:19|20)\d{2}", plain)
    if not year:
        return None
    word = re.match(r"([a-z]+)", plain)
    month = _MONTHS.get(word.group(1)) if word else None
    return int(year.group()), month or (12 if is_end else 1)


def years_of_experience(periods):
    """Counts overlapping periods once. periods: (start, end) dates as written, end may be 'present'."""
    today = date.today()
    spans = []
    for start, end in periods:
        first = _point(start)
        last = _point(end, is_end=True) or (today.year, today.month)
        if first:
            spans.append((first[0] * 12 + first[1], last[0] * 12 + last[1]))
    months, reach = 0, None
    for begin, finish in sorted(spans):
        begin = max(begin, reach) if reach else begin
        if finish > begin:
            months += finish - begin
            reach = finish
    return round(months / 12) if spans else None


def _heading(line):
    plain = re.sub(r"[^a-z ]+", " ", _plain(line)).strip()
    plain = re.sub(r"\s+", " ", plain)
    if not plain or len(plain) > 40:
        return None
    for section, names in _SECTIONS.items():
        if plain in names:
            return section
    return None


def _sections(lines):
    found = {'head': []}
    current = 'head'
    for line in lines:
        section = _heading(line)
        if section:
            current = section
            found.setdefault(current, [])
        else:
            found[current].append(line)
    return found


def _name(lines):
    for line in lines[:8]:
        cleaned = line.strip()
        if _EMAIL.search(cleaned) or re.search(r"\d", cleaned) or _heading(cleaned):
            continue
        words = cleaned.split()
        if 2 <= len(words) <= 4 and all(word[0].isupper() for word in words if word[0].isalpha()):
            return cleaned.title() if cleaned.isupper() else cleaned
    return ''


def _title(lines, name):
    lowered = [line.lower() for line in lines]
    start = lowered.index(name.lower()) + 1 if name.lower() in lowered else 0
    for line in lines[start:start + 5]:
        cleaned = line.strip(" -–—|")
        if not cleaned or _EMAIL.search(cleaned) or _PHONE.search(cleaned) or _LINKEDIN.search(cleaned) or _heading(cleaned):
            continue
        if _POSTCODE.search(cleaned) or _RANGE.search(cleaned) or len(cleaned) > 70 or cleaned.endswith('.'):
            continue
        return cleaned
    return ''


def _location(text):
    postcode = _POSTCODE.search(text)
    if postcode:
        return postcode.group(1)
    for city in _CITIES:
        if re.search(r"(?<![\w-])" + re.escape(city) + r"(?![\w-])", text[:600]):
            return city
    return ''


def _experiences(lines):
    entries, current, previous = [], None, ''
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        match = _RANGE.search(line) or _SINCE.search(line)
        if match:
            groups = match.groups()
            rest = (line[:match.start()] + ' ' + line[match.end():]).strip(" -–—|,:()")
            parts = [part.strip() for part in re.split(r"\s[-–—|@]\s|\s+chez\s+|\s+at\s+|,\s", rest) if part.strip()]
            if not parts and previous and not _BULLET.match(previous):
                parts = [part.strip() for part in re.split(r"\s[-–—|@]\s|\s+chez\s+|\s+at\s+|,\s", previous) if part.strip()]
                if current and current['bullets'] and current['bullets'][-1] == previous:
                    current['bullets'].pop()
            current = {'title': parts[0] if parts else '', 'company': parts[1] if len(parts) > 1 else '',
                       'start': groups[0], 'end': groups[1] if len(groups) > 1 else 'present', 'bullets': []}
            entries.append(current)
        elif current is not None:
            if not current['company'] and not _BULLET.match(line) and len(line) < 60 and not current['bullets']:
                current['company'] = line
            else:
                current['bullets'].append(_BULLET.sub('', line))
        previous = line
    return entries


def _education(lines):
    entries = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        match = _RANGE.search(line) or re.search(r"(?:19|20)\d{2}", line)
        if match:
            rest = (line[:match.start()] + ' ' + line[match.end():]).strip(" -–—|,:()")
            entries.append({'degree': rest, 'school': '', 'date_start': '', 'date_end': match.group(0), 'location': ''})
        elif entries and not entries[-1]['school']:
            entries[-1]['school'] = line
    return entries


def _languages(lines, text):
    found, seen = [], set()
    source = lines or [line for line in text.splitlines() if any(name in line.lower() for name in _LANGUAGE_NAMES)][:4]
    for line in source:
        for part in re.split(r"[,;•·|]|\s{2,}", line):
            lowered = part.lower()
            for name in _LANGUAGE_NAMES:
                if re.search(r"\b" + name + r"\b", lowered) and name not in seen:
                    seen.add(name)
                    level = _LEVEL.search(part)
                    found.append({'lang': name.capitalize(), 'level': level.group(1).capitalize() if level else ''})
    return found


def _skills(lines, text):
    skills = []

    def add(value):
        cleaned = value.strip(" .:-–—()")
        if cleaned and _plain(cleaned) not in (_plain(item) for item in skills):
            skills.append(cleaned)

    for line in lines:
        body = line.split(':', 1)[-1]
        for part in _SPLIT_SKILLS.split(_BULLET.sub('', body)):
            if 2 <= len(part.strip()) <= 35 and len(part.split()) <= 4:
                add(part)
    plain_text = _plain(text)
    for skill in _KNOWN_SKILLS:
        if re.search(r"(?<![\w+#.])" + re.escape(_plain(skill)) + r"(?![\w+#])", plain_text):
            add(skill)
    return skills


def read_cv(text):
    """Returns a truth.json structure from CV text. Unclear facts stay empty for the person to fill."""
    text = re.sub(r"\r\n?", "\n", text or "")
    lines = [line.rstrip() for line in text.split("\n")]
    filled = [line.strip() for line in lines if line.strip()]
    sections = _sections(lines)
    name = _name(filled)
    email = _EMAIL.search(text)
    linkedin = _LINKEDIN.search(text)
    github = _GITHUB.search(text)
    head = "\n".join(sections.get('head', [])) or text[:600]
    phone = _PHONE.search(head)
    entries = _experiences(sections.get('experience', []))
    skills = _skills(sections.get('skills', []), text)
    experiences = []
    for index, entry in enumerate(entries):
        searched = _plain(" ".join(entry['bullets']) + " " + entry['title'])
        stack = [skill for skill in skills if re.search(r"(?<![\w+#.])" + re.escape(_plain(skill)) + r"(?![\w+#])", searched)]
        experiences.append({
            'id': f"experience_{index + 1}", 'company': entry['company'], 'date_start': entry['start'], 'date_end': entry['end'],
            'location': '', 'titles': {'tech': entry['title'], 'consulting': entry['title']}, 'stack': stack,
            'bullets_pool': {'tech': entry['bullets'], 'consulting': entry['bullets']},
        })
    title = _title(filled, name) or (entries[0]['title'] if entries else '')
    return {
        'profile': {
            'name': name, 'email': email.group() if email else '', 'phone': phone.group().strip() if phone else '',
            'linkedin': linkedin.group() if linkedin else '', 'github': github.group() if github else '',
            'location': _location(head + "\n" + text), 'languages': _languages(sections.get('languages', []), text),
            'current_title': title,
        },
        'summaries': {'tech': '', 'consulting': ''},
        'experiences': experiences,
        'education': _education(sections.get('education', [])),
        'certifications': [line.strip() for line in sections.get('certifications', []) if line.strip()],
        'skills': {'tech': {'Compétences': ", ".join(skills)}, 'consulting': {}},
        'source': 'cv_reader',
    }
