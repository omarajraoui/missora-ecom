import re
import json
import os
import subprocess
import resource
import tempfile
import threading

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "templates")
MAX_PARALLEL_COMPILES = int(os.environ.get('MAX_PARALLEL_COMPILES', '1'))
if MAX_PARALLEL_COMPILES < 1:
    raise ValueError('MAX_PARALLEL_COMPILES doit être supérieur à zéro.')
_COMPILE_SLOTS = threading.BoundedSemaphore(MAX_PARALLEL_COMPILES)


def _latex_limits():
    """Set process limits in the child, before exec; no locks or I/O here."""
    for kind, limit in ((resource.RLIMIT_AS, 1024 ** 3), (resource.RLIMIT_CPU, 60),
                        (resource.RLIMIT_FSIZE, 50 * 1024 ** 2), (resource.RLIMIT_NPROC, 512),
                        (resource.RLIMIT_NOFILE, 64), (resource.RLIMIT_CORE, 0)):
        _, hard = resource.getrlimit(kind)
        value = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(kind, (value, value))


def _escape_latex(text):
    """Echappe les caracteres speciaux LaTeX."""
    chars = {
        "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}",
        "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
        "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    }
    return "".join(chars.get(c, c) for c in text)


def _run_pdflatex(tex_path, output_dir, passes=1):
    # TeX may read its installed packages and files in this document directory,
    # never ../, absolute application paths, shell pipes or another tenant.
    directory = os.path.abspath(output_dir)
    source = os.path.basename(tex_path)
    with _COMPILE_SLOTS, tempfile.TemporaryDirectory(prefix='missora-tex-') as home:
        # Installed TeX trees use kpathsea defaults. No application environment,
        # per-user TeX configuration, API credentials or inherited search paths.
        env = {'PATH': os.environ.get('PATH', os.defpath), 'HOME': home, 'TMPDIR': home,
               'TEXMFHOME': home + '/texmf', 'TEXMFVAR': home + '/var',
               'TEXMFCONFIG': home + '/config', 'openin_any': 'p', 'openout_any': 'p'}
        for _ in range(passes):
            result = subprocess.run(
                ["pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode",
                 source], cwd=directory, env=env, preexec_fn=_latex_limits,
                capture_output=True, timeout=90,
            )
            if result.returncode:
                detail = result.stdout[-1500:].decode("utf-8", errors="replace")
                raise RuntimeError(f"Compilation LaTeX échouée pour {tex_path}:\n{detail}")
    pdf = os.path.splitext(tex_path)[0] + ".pdf"
    if not os.path.isfile(pdf):
        raise RuntimeError(f"PDF absent après compilation: {pdf}")


def _build_experiences_latex(adapted_bullets, track, truth):
    """Construit le bloc LaTeX des experiences."""
    latex = ""
    bullet_map = {e["id"]: e["bullets"] for e in adapted_bullets["experiences"]}

    for exp in truth["experiences"]:
        title = exp["titles"][track]
        bullets = bullet_map.get(exp["id"], exp["bullets_pool"][track][:4])

        latex += f"""\\resumeSubheading
{{{_escape_latex(exp['company'])}}}{{{_escape_latex(exp['date_start'])} -- {_escape_latex(exp['date_end'])}}}
{{{_escape_latex(title)}}}{{{_escape_latex(exp['location'])}}}

\\resumeItemListStart
"""
        for b in bullets:
            latex += f"\\resumeItem{{{_escape_latex(b)}}}\n"

        latex += "\\resumeItemListEnd\n\n"
        if exp.get('stack') and truth.get('document_preferences', {}).get('show_experience_stacks', True):
            latex += f"\\textit{{\\small \\textbf{{Stack :}} {_escape_latex(', '.join(exp['stack'][:10]))}.}}\n\n"
        latex += "\\vspace{2pt}\n\n"

    return latex


def _build_education_latex(truth, track):
    """Construit le bloc LaTeX de la formation."""
    latex = ""
    for edu in truth["education"]:
        if edu["id"] in truth.get("document_preferences", {}).get("omit_education_ids", []):
            continue
        latex += f"""\\resumeSubheading
{{{_escape_latex(edu.get('school_short', edu['school']))}}}{{{_escape_latex(edu['date_start'])} -- {_escape_latex(edu['date_end'])}}}
{{{_escape_latex(edu['degree'])}}}{{{_escape_latex(edu['location'])}}}
"""
        if truth.get("document_preferences", {}).get("show_education_memoirs", True) and edu.get("memoir") and edu["memoir"].get(track):
            latex += f"""\\vspace{{3pt}}
\\begin{{itemize}}[leftmargin=0.2in,label={{}}]
\\item\\small{{\\textbf{{M\\'emoire :}} {_escape_latex(edu['memoir'][track])}}}
\\end{{itemize}}\\vspace{{-8pt}}
"""
        latex += "\\vspace{3pt}\n"
    return latex


def _build_skills_latex(truth, track):
    """Construit le bloc LaTeX des competences."""
    latex = ""
    for category, skills in truth["skills"][track].items():
        latex += f"\\textbf{{{_escape_latex(category)}}} : {_escape_latex(skills)} \\\\\n"
    return latex


def _build_languages_latex(truth):
    """Construit le bloc LaTeX des langues."""
    parts = []
    for lang in truth["profile"]["languages"]:
        parts.append(f"\\textbf{{{_escape_latex(lang['lang'])}}} ({_escape_latex(lang['level'])})")
    return " $|$ ".join(parts)


def _resolve_location(truth, offer_analysis):
    """Choisit l'adresse et la localisation en fonction de la ville de l'offre."""
    company_address = offer_analysis.get("company_address", "")
    offer_location = offer_analysis.get("offer_location", company_address).lower()

    locations = truth["profile"].get("locations", {})
    addresses = truth["profile"].get("addresses", {})

    offer_location = offer_location.replace("-", " ")

    # Chercher la ville qui matche
    # Mapping ville → clé d'adresse
    city_to_address_key = {
        "paris": "paris", "lyon": "lyon", "marseille": "marseille", "lille": "lille",
        "toulouse": "paris", "bordeaux": "paris", "nantes": "paris",
        "nice": "marseille", "sophia antipolis": "marseille", "antibes": "marseille",
        "aix en provence": "marseille", "cannes": "marseille", "toulon": "marseille",
        "montpellier": "marseille",
    }
    default_addr = truth.get("profile", {}).get("address", "")
    default_loc = truth.get("profile", {}).get("location", "")
    for city_key, addr_key in city_to_address_key.items():
        if city_key in offer_location:
            return (
                addresses.get(addr_key, addresses.get("paris", default_addr)),
                locations.get(city_key, locations.get(addr_key, locations.get("default", default_loc))),
            )

    # Ile-de-France par défaut
    idf_keywords = ["rueil", "courbevoie", "nanterre", "issy", "boulogne", "saint-denis",
                     "fontenay", "montreuil", "la défense", "la defense", "puteaux",
                     "levallois", "clichy", "massy", "villejuif", "ivry", "plessis"]
    for kw in idf_keywords:
        if kw in offer_location:
            return addresses.get("paris"), locations.get("paris", default_loc)

    # Défaut : Paris
    return addresses.get("paris", default_addr), locations.get("default", default_loc)


def _slugify_company(name):
    """Slugifie le nom d'entreprise pour le nom de fichier."""
    import unicodedata
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = name.lower().replace(" ", "").replace("'", "").replace("-", "")
    name = ''.join(c for c in name if c.isalnum())
    return name[:30]


def document_basename(truth, kind, language='fr'):
    """Short, stable attachment names; each application has its own directory."""
    import re
    import unicodedata
    name = unicodedata.normalize('NFKD', truth.get('profile', {}).get('name') or 'Candidat')
    name = name.encode('ascii', 'ignore').decode()
    name = '_'.join(re.findall(r'[A-Za-z0-9]+', name))[:45] or 'Candidat'
    prefix = 'CV' if kind == 'cv' else ('Cover_Letter' if language == 'en' else 'Lettre')
    return f'{prefix}_{name}'


# The experience, education and skill blocks use these commands. Templates imported
# from Overleaf often lack them: each one is provided only when the template has none.
RESUME_MACROS = r"""
\usepackage{enumitem}
\providecommand{\resumeItem}[1]{\item\small{{#1 \vspace{-2pt}}}}
\providecommand{\resumeSubheading}[4]{\vspace{-2pt}\item
  \begin{tabular*}{1.0\textwidth}[t]{l@{\extracolsep{\fill}}r}
  \textbf{#1} & \textbf{\small #2} \\ \textit{\small#3} & \textit{\small #4} \\
  \end{tabular*}\vspace{-7pt}}
\providecommand{\resumeSubHeadingListStart}{\begin{itemize}[leftmargin=0.0in,label={}]}
\providecommand{\resumeSubHeadingListEnd}{\end{itemize}}
\providecommand{\resumeItemListStart}{\begin{itemize}[leftmargin=0.2in,label=\textbullet]}
\providecommand{\resumeItemListEnd}{\end{itemize}\vspace{-5pt}}
"""


def with_resume_macros(template):
    """Adds the missing resume commands just before \\begin{document}."""
    if '\\begin{document}' not in template:
        return template
    # The blocks are \\item entries: they need a list around them when the template gives none.
    for key in ('<<experiences>>', '<<education>>'):
        at = template.find(key)
        if at >= 0 and not re.search(r'\\resumeSubHeadingListStart\s*$', template[:at]):
            template = template.replace(key, '\\resumeSubHeadingListStart\n' + key + '\n\\resumeSubHeadingListEnd', 1)
    return template.replace('\\begin{document}', RESUME_MACROS + '\\begin{document}', 1)


def _french_header(truth, offer_analysis):
    """The fixed French title and summary, chosen by the stack the offer is about.

    A React or Java offer gets its own header; the general one (DevOps, AI) stays for the rest."""
    preferences = truth.get('document_preferences', {})
    text = ' '.join([offer_analysis.get('title_suggestion') or '', offer_analysis.get('position') or '',
                     ' '.join(offer_analysis.get('keywords') or [])]).lower()
    by_focus = preferences.get('fr_header_by_focus') or {}
    if re.search(r'\breact', text) and 'react native' not in text and by_focus.get('react'):
        return by_focus['react']
    if re.search(r'\b(java|spring)\b', text) and by_focus.get('java'):
        return by_focus['java']
    return preferences.get('fr_header', {})


def compile_cv(truth, offer_analysis, adapted_bullets, output_dir, templates_dir=None):
    """Compile le CV en PDF."""
    from src.profile_language import localize_truth
    language = offer_analysis.get("language", "fr")
    truth = localize_truth(truth, language)
    track = offer_analysis["track"]

    tpl_dir = templates_dir or TEMPLATES_DIR
    template_path = os.path.join(tpl_dir, "cv_english.tex" if language == "en" else "cv_master.tex")
    if language == "en" and not os.path.isfile(template_path):
        template_path = os.path.join(TEMPLATES_DIR, "cv_english.tex")
    with open(template_path, "r") as f:
        template = with_resume_macros(f.read())

    if language == 'en':
        template = template.replace(r'\usepackage[french]{babel}', r'\usepackage[english]{babel}')
        for fr, en in [(r"Exp\'erience Professionnelle", 'Professional Experience'), ('Formation', 'Education'),
                       (r"Comp\'etences Techniques", 'Technical Skills'), ('Langues', 'Languages')]:
            template = template.replace(fr, en)
    photo_path = os.path.join(tpl_dir, 'profile_photo.png')
    if not templates_dir and not os.path.isfile(photo_path):
        photo_path = os.path.join(TEMPLATES_DIR, 'profile_photo.png')
    if '<<photo_path>>' in template and not os.path.isfile(photo_path):
        raise RuntimeError('Photo du CV absente : profile_photo.png')
    if '<<photo_path>>' in template and os.path.isfile(photo_path):
        import shutil
        os.makedirs(output_dir, exist_ok=True)
        shutil.copyfile(photo_path, os.path.join(output_dir, 'profile_photo.png'))
        photo_path = 'profile_photo.png'
    # The address describes the candidate, not the advertised workplace.
    location = truth.get('profile', {}).get('location', '')
    header = _french_header(truth, offer_analysis) if language == 'fr' else {}

    profile = truth.get("profile", {})
    summaries = truth.get("summaries", {})
    replacements = {
        "<<name>>": _escape_latex(profile.get("name", "")),
        "<<title>>": _escape_latex(header.get("title") or offer_analysis.get("title_suggestion", "")),
        "<<photo_path>>": r"\detokenize{" + photo_path + "}",
        "<<phone>>": _escape_latex(profile.get("phone", "")),
        "<<email>>": _escape_latex(profile.get("email", "")),
        "<<linkedin>>": _escape_latex(profile.get("linkedin", "")),
        "<<linkedin_short>>": _escape_latex(profile.get("linkedin", "")),
        "<<github>>": profile.get("github", ""),
        "<<location>>": _escape_latex(location),
        "<<summary>>": _escape_latex(header.get("summary") or offer_analysis.get("adapted_summary") or summaries.get(track, "")),
        "<<experiences>>": _build_experiences_latex(adapted_bullets, track, truth),
        "<<education>>": _build_education_latex(truth, track),
        "<<skills>>": _build_skills_latex(truth, track),
        "<<languages>>": _build_languages_latex(truth),
    }

    tex_content = template
    for placeholder, value in replacements.items():
        tex_content = tex_content.replace(placeholder, value)

    os.makedirs(output_dir, exist_ok=True)
    base_name = document_basename(truth, 'cv', language)

    tex_path = os.path.join(output_dir, f"{base_name}.tex")
    with open(tex_path, "w") as f:
        f.write(tex_content)

    _run_pdflatex(tex_path, output_dir, passes=2)

    return os.path.join(output_dir, f"{base_name}.pdf")


def compile_letter(letter_data, truth, output_dir, offer_analysis=None, templates_dir=None):
    """Compile la lettre de motivation en PDF."""
    os.makedirs(output_dir, exist_ok=True)

    from src.profile_language import localize_truth
    truth = localize_truth(truth, (offer_analysis or {}).get("language", "fr"))
    profile = truth.get('profile', {})
    name = profile.get('name', '') or 'Candidat'
    name_parts = name.split()
    first_name = name_parts[0] if name_parts else ''
    last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ''
    linkedin_raw = profile.get('linkedin', '') or ''
    linkedin_short = linkedin_raw.replace('linkedin.com/in/', '').replace('https://', '').replace('http://', '')

    # Résoudre l'adresse en fonction de la localisation de l'offre
    if offer_analysis:
        address, _ = _resolve_location(truth, offer_analysis)
    else:
        # Fallback: deviner depuis company_address dans letter_data
        fake_analysis = {"company_address": letter_data.get("company_address", "")}
        address, _ = _resolve_location(truth, fake_analysis)

    tpl_dir = templates_dir or TEMPLATES_DIR
    template_path = os.path.join(tpl_dir, "letter_master.tex")
    with open(template_path, "r") as f:
        template = f.read()

    if (offer_analysis or {}).get('language') == 'en':
        from src.employment import is_salaried
        subject = 'Position:' if is_salaried(offer_analysis) else 'Freelance assignment:'
        template = template.replace(r'\usepackage[french]{babel}', r'\usepackage[english]{babel}')
        template = template.replace('Mission freelance :', subject).replace('Poste :', subject)
        template = template.replace(r"Je vous prie d'agr\'eer, Madame, Monsieur, l'expression de mes salutations distingu\'ees.", 'Yours sincerely,')
        template = template.replace('Madame, Monsieur,', 'Dear Hiring Team,')

    company_name = letter_data.get("company_name", "")
    company_address = letter_data.get("company_address", "")
    position = letter_data.get("position", letter_data.get("subject", ""))

    # Sanitize body: replace any remaining [Entreprise] / [Poste] placeholders
    import re as _re
    body = letter_data.get("body", "")
    if company_name:
        body = _re.sub(
            r'\[(?:Entreprise|Nom de l\'entreprise|Société|Company|entreprise|société)\]',
            company_name, body, flags=_re.IGNORECASE,
        )
    if position:
        body = _re.sub(
            r'\[(?:Poste|Position|Titre|titre du poste|poste)\]',
            position, body, flags=_re.IGNORECASE,
        )

    replacements = {
        "<<name>>": profile.get("name", ""),
        "<<first_name>>": first_name or "",
        "<<last_name>>": last_name or "",
        "<<phone>>": profile.get("phone", "") or "",
        "<<address>>": address or "",
        "<<email>>": profile.get("email", "") or "",
        "<<linkedin>>": profile.get("linkedin", "") or "",
        "<<linkedin_short>>": linkedin_short or "",
        "<<company_name>>": _escape_latex(company_name or ""),
        "<<company_address>>": _escape_latex(company_address or ""),
        "<<position>>": _escape_latex(position or ""),
        "<<body>>": _escape_latex(body or ""),
    }

    tex_content = template
    for placeholder, value in replacements.items():
        tex_content = tex_content.replace(placeholder, value or "")

    base_name = document_basename(truth, 'letter', (offer_analysis or {}).get('language', 'fr'))

    tex_path = os.path.join(output_dir, f"{base_name}.tex")
    with open(tex_path, "w") as f:
        f.write(tex_content)

    _run_pdflatex(tex_path, output_dir)

    return os.path.join(output_dir, f"{base_name}.pdf")
