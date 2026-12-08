"""Conservative, explainable triage of freelance missions for a verified profile."""

import re
from functools import lru_cache

from src.document_quality import TECHNOLOGIES, contains, normalized
from src.search_profile import EMPTY_PROFILE, SOFTWARE_RULES


_FAR_COUNTRIES = ("united states", "etats-unis", "canada", "australia", "australie", "india", "inde")
# Mobility covers France: a location that names another country stays out.
_FOREIGN_PLACE = re.compile(r"\b(?:russie|russia|oblast|royaume-uni|united kingdom|england|angleterre|london|londres|allemagne|germany|"
                            r"deutschland|espagne|spain|portugal|belgique|belgium|suisse|switzerland|luxembourg|italie|italy|pays-bas|"
                            r"netherlands|pologne|poland|roumanie|romania|ukraine|maroc|morocco|tunisie|algerie|dubai|emirats|"
                            r"singapore|singapour|japan|japon|china|chine|brasil|brazil|mexico|mexique|argentina|colombia)\b")
_DIRECT_SOURCES = {"company", "himalayas", "freelancerepublik", "insitoo", "mindquest", "n8n_community"}
_YEARS_ARE_A_WISH = re.compile(r"\b\d{1,2}\+?\s*(?:ans|years)\b.{0,50}\b(?:souhaitee?s?|appreciee?s?|ideal|idealement|preferred|nice to have)\b|"
                               r"\b(?:idealement|ideally|de preference|preferably)\b.{0,50}\b\d{1,2}\+?\s*(?:ans|years)\b")
_YEARS_UNIT = r"(?:years?|ans?|annees?)"
RULES_VERSION = "2026-11-10a"
_LEVEL_IN_TEXT = re.compile(
    r"\b(?:profil|consultante?|developpeuse|developpeur|ingenieure?|engineer|developer)(?:\s+[\w/+.-]+){0,3}?\s+(?:tres\s+)?(?:senior|confirmee?|experimentee?)\b|"
    r"\bsenior\s+(?:[\w-]+\s+){0,2}?(?:developer|engineer|developpeur|ingenieur)\b")
_SEVERAL_LEVELS = re.compile(r"\bjunior\b[^.\n]{0,30}\b(?:confirmee?|senior)\b|\b(?:confirmee?|senior)\b[^.\n]{0,30}\bjunior\b")
_SALARIED_IN_TEXT = re.compile(r"\b(?:en cdi|cdi cadre|poste en cdi|contrat en cdi|cdi a pourvoir|permanent position)\b")
_BOTH_CONTRACTS = re.compile(r"\bcdi\s*(?:/|ou|et)\s*(?:freelance|independant)|\b(?:freelance|independant)\s*(?:/|ou|et)\s*cdi\b")
_FREELANCE_IN_TEXT = re.compile(r"\b(?:freelance|independant|portage|tjm)\b")
_OPTIONAL_WORDING = re.compile(r"\b(?:apprecie(?:e|s|es)?|souhaitee?s?|serait un plus|est un plus|un plus|optionnel(?:le)?s?|facultati(?:f|ve)s?|preferred|nice to have)\b")
_CENTRAL_LEAD = r"(?:principalement|majoritairement|exclusivement|100\s*%|stack principale|indispensables?|imperatifs?|imperatives?|obligatoires?)"
_RATE_RANGE = re.compile(r"(\d[\d\s\u00a0\u202f]{1,6})(?:\s*(?:-|–|a|à)\s*(\d[\d\s\u00a0\u202f]{1,6}))?\s*(?:€|eur\b|euros?\b)")
_RATE_IN_TEXT = re.compile(
    r"\btjm\b[^0-9\n]{0,20}(\d{3,4})(?:\s*(?:-|a)\s*(\d{3,4}))?|(\d{3,4})\s*(?:€|euros?)\s*(?:/|par\s+)\s*(?:j\b|jour)")
# Facts most listings never state: they stay to confirm, but they are not a mismatch with the profile.
_TO_CONFIRM_GAPS = ("Expérience minimale non précisée", "Ouverture et conditions à confirmer sur la fiche source",
                    "Rythme de présence à confirmer", "Type de contrat à confirmer",
                    "Annonce CDI ou freelance : voie indépendante à confirmer", "Plusieurs niveaux recherchés : besoin à ton niveau à confirmer")


@lru_cache(maxsize=64)
def _terms(terms):
    """Matches any of the given words or phrases, as whole words."""
    return re.compile(r"(?<![\w])(?:" + "|".join(re.escape(normalized(term)) for term in terms) + r")(?![\w])") if terms else None


def _has(text, terms):
    pattern = _terms(tuple(terms))
    return bool(pattern and pattern.search(text))


def contract_kind(value):
    """Reduces the many labels of job boards to one kind. Empty when the label says nothing."""
    text = normalized(value)
    if re.search(r"\b(?:freelance|independant|independent|contractor|portage|b2b|self.employed)\b", text):
        return "freelance"
    if re.search(r"\b(?:alternance|apprentissage|apprenticeship|professionnalisation)\b", text):
        return "alternance"
    if re.search(r"\b(?:stage|internship|intern)\b", text):
        return "stage"
    if re.search(r"\b(?:interim|temporary)\b", text):
        return "interim"
    if re.search(r"\b(?:cdd|fixed.term|duree determinee)\b", text):
        return "cdd"
    if re.search(r"\b(?:cdi|permanent|duree indeterminee|full.time|temps plein)\b", text):
        return "cdi"
    return ""


# Only explicit job-location / residence clauses count. A country in a company
# presentation or a customer list is not evidence of an eligibility restriction.
_LOCATION_CLAUSE = re.compile(
    r"\b(?:job location|work location|(?<!company )(?<!office )location|lieu (?:du poste|de travail)|localisation)\s*:\s*([^\n;.!?]{1,120})|"
    r"(?:must|required to) (?:be )?(?:based|located|reside|live) in\s+([^\n;.!?]{1,100})|"
    r"(?:role|position|job) (?:is )?(?:based|located) in\s+([^\n;.!?]{1,100})|"
    r"(?:poste|mission) (?:est |sera )?(?:basee?|situee?|localisee?)\s+(?:en|au|aux)\s+([^\n;.!?]{1,100})|"
    r"(?:residence obligatoire|vous devez (?:etre base(?:e)?|resider))\s+(?:en|au|aux)\s+([^\n;.!?]{1,100})"
)
_COUNTRY_NAMES = {
    "Autriche": ("austria", "autriche"), "Allemagne": ("germany", "allemagne", "deutschland"),
    "Belgique": ("belgium", "belgique"), "Espagne": ("spain", "espagne"),
    "Italie": ("italy", "italie"), "Pays-Bas": ("netherlands", "pays-bas"),
    "Suisse": ("switzerland", "suisse"), "Portugal": ("portugal",),
    "Royaume-Uni": ("united kingdom", "royaume-uni", "uk"),
    "États-Unis": ("united states", "etats-unis", "usa"), "Canada": ("canada",),
    "Australie": ("australia", "australie"), "Inde": ("india", "inde"),
    "Pologne": ("poland", "pologne"), "Irlande": ("ireland", "irlande"),
    "Suède": ("sweden", "suede"), "Danemark": ("denmark", "danemark"),
    "Norvège": ("norway", "norvege"), "Finlande": ("finland", "finlande"),
    "Luxembourg": ("luxembourg",), "Roumanie": ("romania", "roumanie"),
    "Hongrie": ("hungary", "hongrie"), "Grèce": ("greece", "grece"),
    "Tchéquie": ("czechia", "czech republic", "tchequie"),
    "Singapour": ("singapore", "singapour"), "Japon": ("japan", "japon"),
    "Chine": ("china", "chine"), "Brésil": ("brazil", "bresil"),
    "Mexique": ("mexico", "mexique"), "Afrique du Sud": ("south africa", "afrique du sud"),
    "Maroc": ("morocco", "maroc"), "Tunisie": ("tunisia", "tunisie"),
}


def location_contradiction(offer):
    """Flag explicit foreign job locations against a French feed label.

    Deliberately conservative: no geocoding of ambiguous cities, no inference
    from arbitrary country mentions. Remote does not prove eligibility in France.
    """
    location = normalized(offer.get("location", ""))
    if not re.search(r"\b(?:france|paris|lyon|lille|marseille|bordeaux|toulouse|nantes)\b", location):
        return None
    description = normalized(offer.get("description", ""))
    for match in _LOCATION_CLAUSE.finditer(description):
        clause = next(value for value in match.groups() if value)
        # Explicitly multi-country locations including France are compatible.
        if re.search(r"\bfrance\b", clause):
            continue
        for country, aliases in _COUNTRY_NAMES.items():
            if any(re.search(r"\b" + re.escape(alias) + r"\b", clause) for alias in aliases):
                return f"Lieu à vérifier : fiche indiquant {offer.get('location')}, description indiquant {country}. Accès depuis la France non confirmé."
    return None


def daily_rate(offer):
    """Returns (min, max) in euros per day, or None when no euro daily rate is stated."""
    salary = str(offer.get("salary") or "")
    if re.search(r"\b(?:par an|annuel|par mois|mensuel|par heure|horaire|week|semaine|month|year)\b|/\s*(?:an|mois|h)\b", normalized(salary)):
        return None
    match = _RATE_RANGE.search(salary)
    if match:
        low = int(re.sub(r"\D", "", match.group(1)))
        high = int(re.sub(r"\D", "", match.group(2))) if match.group(2) else low
    else:
        found = _RATE_IN_TEXT.search(normalized(offer.get("description", "")))
        if not found:
            return None
        low = int(found.group(1) or found.group(3))
        high = int(found.group(2)) if found.group(2) else low
    # Outside this range the figure is an annual salary or a typo, not a daily rate.
    return (low, high) if 100 <= low <= 3000 and low <= high <= 5000 else None


def without_optional(text):
    """Drops what a listing only wishes for: a wish must not count as a requirement."""
    kept = []
    for sentence in re.split(r"(?<=[.;!?])\s+", text):
        wish = _OPTIONAL_WORDING.search(sentence)
        if not wish:
            kept.append(sentence)
        elif len(sentence) > 200:
            # Unpunctuated listing: only what follows the wish can be set aside safely.
            kept.append(sentence[:wish.start()])
    return " ".join(kept)


def central_gaps(title, description, known, terms):
    """Tools at the heart of the job that the person lacks. Returns (central, exclusive)."""
    central, exclusive = [], []
    for term in terms:
        if contains(known, term):
            continue
        word = r"(?<![\w#+.])" + re.escape(normalized(term)) + r"(?![\w#+])"
        if re.search(r"(?:majoritairement|exclusivement|100\s*%)(?:\s+[\w-]+){0,3}?\s+" + word, description):
            exclusive.append(term)
        # Named in the title, announced as essential, or the subject of the whole listing.
        if (contains(title, term) or re.search(_CENTRAL_LEAD + r"[^.\n]{0,45}?" + word, description)
                or len(re.findall(word, description)) >= 3):
            central.append(term)
    return central, exclusive


def level_doubt(title, description):
    """A level named by the listing: "several" when a junior is wanted too, "above" otherwise."""
    text = title + " . " + description
    if _SEVERAL_LEVELS.search(text):
        return "several"
    return "above" if _LEVEL_IN_TEXT.search(text) else None


_REACT = re.compile(r"\breact(?:\s*\.?\s*js)?\b(?![\s-]*native)", re.I)
_REACT_NATIVE = re.compile(r"\breact[\s-]*native\b", re.I)
_JAVA = re.compile(r"\bjava\b(?!\s*script)|\bspring\b|\bj2ee\b|\bjee\b", re.I)
_UI_WORK = re.compile(r"(?:developp\w*|concev\w*|realis\w*|build\w*|develop\w*)[^.]{0,60}(?:interface|front|ui|ecran|composant|component)[^.]{0,40}\breact\b(?![\s-]*native)", re.I)
# Île-de-France beyond Paris: a mission there is priced like Paris.
IDF_TOWNS = ("paris", "ile-de-france", "ile de france", "courbevoie", "nanterre", "saint-denis", "saint denis", "saint-ouen", "boulogne",
             "issy", "levallois", "puteaux", "la defense", "neuilly", "montrouge", "rueil", "suresnes", "clichy", "montreuil", "vincennes",
             "ivry", "vitry", "creteil", "massy", "palaiseau", "saclay", "evry", "guyancourt", "versailles", "velizy", "saint-quentin-en-yvelines",
             "cergy", "argenteuil", "noisy", "bry-sur-marne", "marne-la-vallee", "roissy", "gennevilliers", "colombes", "hauts-de-seine",
             "seine-saint-denis", "val-de-marne", "val-d'oise", "essonne", "yvelines", "seine-et-marne")
_FOCUS_LABELS = {"react": "Mission React", "java": "Mission Java"}


def focus_rank(offer, search):
    """1 for the first stack the user favours, 2 for the second, 3 otherwise.

    The stack must be the heart of the job: in the title, or, for React, an
    interface the job explicitly asks to build. React Native is mobile work."""
    focus = [normalized(item) for item in search.get("focus_stacks") or []]
    title = offer.get("title") or ""
    # A title that also names a technology the user lacks (.NET React, Go / React) is not their mission.
    if any(gap.startswith(("Compétences du titre non attestées", "Cœur du poste hors")) for gap in offer.get("fit_gaps") or []):
        return 3, ""
    description = normalized(offer.get("description") or "")
    if re.search(r"\bmobile\b", title, re.I) or _REACT_NATIVE.search(title) or _REACT_NATIVE.search(description):
        return 3, ""
    # Aliases the gap detection may miss: "Next JS" for next.js, "Node JS" for node.js.
    loose_title = normalized(title).replace(".", " ")
    if any(re.search(r"\b" + re.escape(term.replace(".", " ")).replace(r"\ ", r"\s*") + r"\b", loose_title)
           for term in search.get("gap_terms") or [] if term not in ("go",)):
        return 3, ""
    for rank, stack in enumerate(focus[:2], start=1):
        if stack == "react":
            central = bool(_REACT.search(title)) or bool(_UI_WORK.search(description))
            if central and not _REACT_NATIVE.search(title):
                return rank, _FOCUS_LABELS["react"]
        elif stack == "java" and _JAVA.search(title):
            return rank, _FOCUS_LABELS["java"]
    return 3, ""


def experience_band(offer, search):
    """0: accessible within the user's ceiling, 1: unknown, 2: one year above, 3: more.

    0 in older scans means "not found", so it reads as unknown unless the title says junior."""
    ceiling = search.get("focus_max_experience") or search.get("experience_years") or 3
    years = offer.get("experience_min") or 0
    if not years:
        # A stated number wins; "junior" only fills in when the offer gives none.
        return 0 if re.search(r"\b(junior|debutant|jeune diplome|entry level)\b", normalized(offer.get("title") or "")) else 1
    return 0 if years <= ceiling else 2 if years <= ceiling + 1 else 3


# Gaps that make an offer not worth sending: the price, the level or the pay is wrong.
_BLOCKING_GAPS = ("TJM bas", "Salaire annuel annoncé sous ton minimum", "Niveau senior ou rôle de direction demandé")
# Gaps that are normal for most listings and only need a question in the message.
_ROUTINE_GAPS = _TO_CONFIRM_GAPS + ("Description trop courte pour confirmer l'adéquation", "Lieu exact ou accès depuis la France à confirmer",
                                    "Fourchette de salaire à négocier pour atteindre ton minimum", "Statut indépendant depuis la France à confirmer")
VERDICT_BANDS = {"go": 0, "prep": 0, "try": 1, "maybe": 1, "skip": 2}


def stretch_limit(search):
    """The most years an offer may ask and still be tried: below 5 by default, 5 and more is out of reach."""
    return search.get("stretch_max_experience") or 4


def verdict(offer):
    """A plain answer to "should I send this?", with the one point that decides it.

    go: React or Java mission, nothing to prepare. prep: send it, but get ready to
    answer one point (a technology named in the text, the level). maybe: a fitting
    offer outside React and Java. skip: wrong price, level or stack."""
    gaps = offer.get("fit_gaps") or []
    blocking = next((gap for gap in gaps if gap.startswith(_BLOCKING_GAPS)), None)
    if offer.get("fit_status") == "exclude":
        return "skip", (gaps[0] if gaps else "Hors de ta recherche")
    if blocking:
        return "skip", blocking
    years = offer.get("experience_min") or 0
    # One experience policy: what qualification let through above the ceiling is a try, never a silent skip.
    stretch = next((gap for gap in gaps if gap.endswith(("tente ta chance", "à tenter"))), None)
    if stretch and offer.get("focus_rank", 3) < 3:
        return "try", f"{years:g} ans demandés : appuie sur les JO 2024 et le freelance" if years else stretch
    trainer = any(reason.startswith("Exception formateur") for reason in offer.get("fit_reasons") or [])
    if offer.get("experience_band") == 3 and not trainer:
        return "skip", f"{offer.get('experience_min'):g} ans minimum demandés"
    focus = offer.get("focus_rank", 3)
    if focus >= 3:
        if offer.get("fit_status") == "priority" or offer.get("fit_tier") == "strong":
            return "maybe", "Hors React et Java, mais compatible avec ton profil"
        title_gap = next((gap for gap in gaps if gap.startswith(("Compétences du titre", "Cœur du poste"))), None)
        return "skip", title_gap or "Ni React ni Java au cœur du poste"
    to_prepare = next((gap for gap in gaps if not gap.startswith(_ROUTINE_GAPS)), None)
    if to_prepare:
        named = re.match(r"(?:Technologies demandées non attestées|Notions seulement) : (.+)", to_prepare)
        if named:
            return "prep", "Prépare une réponse sur " + named.group(1) + ", citée dans l'offre"
        if to_prepare.startswith("Profil senior ou confirmé"):
            return "prep", "Profil confirmé mentionné : appuie sur les JO 2024 et le freelance"
        return "prep", to_prepare
    rate = offer.get("daily_rate_max")
    # The stack is already shown as a tag: the reason only adds the rate.
    if rate:
        return "go", f"Rien de bloquant, jusqu'à {rate} € par jour"
    if offer.get("contract_band") == 2:
        return "go", "Rien de bloquant. Demande la fourchette de salaire"
    return "go", "Rien de bloquant. Demande le TJM dans ton message"


def offer_order_key(offer):
    """One order for the scan, the API and the dashboard (byFocus in App.jsx)."""
    return (VERDICT_BANDS.get(offer.get("verdict"), 0), offer.get("focus_rank", 3),offer.get("contract_band", 1), offer.get("experience_band", 1), -(offer.get("opportunity_priority") or 0),
            -(offer.get("rate_bonus") or 0), offer.get("days_ago", 99) if offer.get("days_ago") is not None else 99)


def rate_floor(location, remote, search):
    """The daily rate floor: lower outside the preferred cities, where rates are lower too.

    A fully remote mission is priced like one in the preferred cities."""
    floor = search.get("min_daily_rate")
    outside = search.get("min_daily_rate_outside_paris")
    in_paris_area = re.search(r"(?:^|[\s,(])(75|77|78|91|92|93|94|95)(?:\d{3})?\b", location or "") or any(
        town in (location or "") for town in IDF_TOWNS) or any(
        normalized(city) in (location or "") for city in search.get("preferred_cities") or [])
    if outside and location and remote != "full" and not in_paris_area:
        return outside
    return floor


def _rank(offer, title, location, remote, search, match_count, title_gap_count, requirement_gap_count, notion_gap_count, strong, gap_count, doubt=0):
    """Orders offers that are not fully verified. Below 100 so verified offers always come first."""
    points = 30 + (10 if strong else 0) + min(match_count * 4, 20)
    if any(contains(title, keyword) for keyword in search["title_keywords"]):
        points += 20
    if any(normalized(city) in location for city in search["preferred_cities"]):
        points += 10
    elif remote == "full":
        points += 6
    low_rate = rate_floor(location, remote, search)
    if offer.get("daily_rate_max"):
        # A range only partly above the floor is a negotiation, not a confirmed rate.
        points += -6 if low_rate and offer["daily_rate_max"] < low_rate else 4 if low_rate and offer["daily_rate_min"] < low_rate else 8
        if search.get("target_daily_rate") and offer["daily_rate_max"] >= search["target_daily_rate"]:
            points += 4
    experience = offer.get("experience_min") or 0
    if experience:
        points += 8 if experience <= (search.get("experience_years") or 3) else -6
    if "junior" in title:
        points += 6
    age = offer.get("days_ago", 99)
    points += 4 if age <= 3 else 2 if age <= 7 else 0
    if search.get('preferred_sectors') and any(normalized(term) in normalized(str(offer.get('sector', '')) + ' ' + offer.get('description', '')) for term in search['preferred_sectors']):
        points += 5
    points -= min(title_gap_count * 8, 16) + min(requirement_gap_count * 6, 24) + min(notion_gap_count * 3, 9)
    points -= min(gap_count, 5) + doubt
    return max(1, min(points, 99))


def qualify_offer(offer, truth, search=None):
    """Attach a triage verdict. Unknown facts stay in the review queue."""
    # No complete profile given: the rules of the software market apply, as for a call with a CV only.
    base = EMPTY_PROFILE if search and "target_titles" in search else {**EMPTY_PROFILE, **SOFTWARE_RULES}
    search = {**base, **(search or {})}
    title = normalized(offer.get("title", ""))
    description = normalized(offer.get("description", ""))
    location = normalized(offer.get("location", "")).replace("’", "'")
    contract = normalized(offer.get("contract", ""))
    remote = offer.get("remote") or ""
    source = normalized(offer.get("source", ""))
    reasons, gaps = [], []
    offer["location_warning"] = location_contradiction(offer)
    match_count = 0
    title_gap_count = 0
    requirement_gap_count = 0
    notion_gap_count = 0
    doubt = 0
    offer["fit_rules_version"] = RULES_VERSION
    rate = daily_rate(offer)
    offer["daily_rate_min"], offer["daily_rate_max"] = rate if rate else (None, None)
    floor = rate_floor(location, remote, search)
    offer["rate_low"] = bool(rate and floor and rate[1] < floor)

    def result(status):
        offer["fit_status"] = status
        offer["fit_reasons"] = reasons
        offer["fit_gaps"] = gaps
        offer["fit_to_confirm"] = [gap for gap in gaps if gap in _TO_CONFIRM_GAPS]
        strong = status == "review" and match_count >= 2 and len(offer["fit_to_confirm"]) == len(gaps)
        offer["fit_tier"] = "strong" if strong else status
        offer["focus_rank"], offer["focus_reason"] = focus_rank(offer, search)
        offer["experience_band"] = experience_band(offer, search)
        kind = contract_kind(offer.get("contract") or "")
        offer["contract_band"] = 0 if kind == "freelance" else 2 if kind else 1  # freelance first, then unknown, then salaried
        target = search.get("target_daily_rate")
        offer["rate_bonus"] = 1 if rate and target and rate[1] >= target else 0
        offer["opportunity_priority"] = (100 if status == "priority" else
            _rank(offer, title, location, remote, search, match_count, title_gap_count, requirement_gap_count, notion_gap_count, strong, len(gaps), doubt)
            if status == "review" else 0)
        offer["verdict"], offer["verdict_reason"] = verdict(offer)
        return offer

    # A company's own career feed lists only open roles: there, an old date does not mean a closed one.
    too_old = offer.get('days_ago', 0) > 30 and offer.get('source') != 'company'
    if offer.get('availability_status') in ('expired', 'closed') or too_old:
        gaps.append('Annonce expirée ou publiée depuis plus de 30 jours')
        return result('exclude')

    kind = contract_kind(contract)
    if kind and kind not in search["contract_types"]:
        gaps.append("Statut indépendant non confirmé" if search["contract_types"] == ["freelance"] else "Type de contrat différent de ta recherche")
        return result("exclude")
    if not kind:
        if search["contract_types"] == ["freelance"]:
            gaps.append("Statut indépendant non confirmé")
            return result("exclude")
        gaps.append("Type de contrat à confirmer")
    if "cdi" not in search["contract_types"] and re.match(r"^\s*\(?cdi\)?(?:\s|$)", title):
        gaps.append("Annonce marquée CDI malgré son étiquette freelance")
        return result("exclude")
    if not offer.get("url", "").startswith(("https://", "http://")):
        gaps.append("Lien de candidature absent")
        return result("exclude")
    if _has(title, search.get("always_excluded_titles") or []):
        gaps.append("Métier éloigné de ta recherche")
        return result("exclude")
    is_trainer = bool(_has(title, ("formateur", "formatrice", "trainer")) and _has(title, search["training_keywords"]))
    if _has(title, search["excluded_titles"]) and not is_trainer:
        gaps.append("Métier éloigné de ta recherche")
        return result("exclude")
    if search["target_titles"] and not _has(title, search["target_titles"]) and not is_trainer:
        gaps.append("Métier visé absent du titre")
        return result("exclude")
    if _has(title, search["blocked_levels"]):
        gaps.append("Niveau senior ou rôle de direction demandé")
        return result("exclude")
    if title.startswith(("desarrollador", "consultor/a")):
        gaps.append("Annonce en espagnol, langue non indiquée dans le profil")
        return result("exclude")
    if re.search(r"\b(?:latam|latin america|latin-american|amerique latine)\b", description):
        gaps.append("Résidence en Amérique latine demandée dans la description")
        return result("exclude")
    if re.search(r"\b(?:gmt|utc)\s*\+?\s*(?:7|8|9)\b", description):
        gaps.append("Fuseau asiatique exigé dans la description")
        return result("exclude")
    if re.search(r"train next-generation ai systems|coding tasks for ai to solve|ai model evaluator|reinforcement learning environments", description):
        gaps.append("Mission d'entraînement de modèles, hors développement logiciel recherché")
        return result("exclude")
    if re.search(r"expert.level proficiency|demonstrated mastery", description):
        gaps.append("Maîtrise de niveau expert exigée")
        return result("exclude")

    if _has(title + ' ' + description + ' ' + normalized(offer.get('company', '')), search.get('excluded_keywords') or []):
        gaps.append('Un critère exclu de ta recherche figure dans cette offre')
        return result('exclude')
    accepted_city = next((city for city in search["accepted_cities"] if normalized(city) in location), None)
    if remote == "full" and search["accept_remote"]:
        if any(country in location for country in _FAR_COUNTRIES) and not any(
            token in location for token in ("worldwide", "monde", "europe", "eu", "france")):
            gaps.append("Télétravail limité à un autre pays")
            return result("exclude")
        reasons.append("Télétravail complet annoncé")
    elif accepted_city or (not search["accepted_cities"] and location not in ("", "france", "localisation a verifier", "remote", "teletravail")):
        reasons.append("Lieu dans ta zone de recherche" if accepted_city else f"Lieu : {offer.get('location')}")
        if remote not in ("partial", "punctual"):
            gaps.append("Rythme de présence à confirmer")
    elif location in ("", "france", "localisation a verifier", "remote", "teletravail"):
        gaps.append("Lieu exact ou accès depuis la France à confirmer")
    elif search.get('mobility') and not _FOREIGN_PLACE.search(location) and not any(country in location for country in _FAR_COUNTRIES):
        gaps.append('Lieu hors de ta zone habituelle : mobilité et présence à confirmer')
    else:
        gaps.append("Lieu incompatible sans télétravail complet confirmé")
        return result("exclude")

    # Additional opt-in search preferences. Absent for the owner's existing profile:
    # they never change its scores or facts, and never flow into CV generation.
    from src.search_constraints import preference_gaps
    gaps.extend(preference_gaps(offer, search))

    evidence = " ".join(str(value) for exp in truth.get("experiences", []) for value in exp.get("stack", []))
    evidence += " " + str(truth.get("skills", {}))
    evidence += " " + " ".join(search["mastered"])
    notions = " ".join(search["notions"])
    searched = title + " " + description + " " + normalized(" ".join(offer.get("skills_listed") or []))
    matched = [tech for tech in TECHNOLOGIES if contains(searched, tech) and contains(evidence, tech)]
    matched += [tech for tech in search["mastered"] if contains(searched, tech) and tech not in matched]
    match_count = len(matched)
    offer["matched_skills"] = matched
    known = evidence + " " + notions
    title_missing = [tech for tech in TECHNOLOGIES if contains(title, tech) and not contains(known, tech)]
    title_missing += [tech for tech in search["gap_terms"] if contains(title, tech) and not contains(known, tech)
                      and tech not in (normalized(x) for x in title_missing)]
    title_gap_count = len(title_missing)
    if title_missing:
        gaps.append("Compétences du titre non attestées : " + ", ".join(dict.fromkeys(title_missing)))
    if matched:
        reasons.append("Compétences en commun : " + ", ".join(matched[:5]))
    else:
        gaps.append("Aucune de tes compétences trouvée dans l'annonce")

    # A zero in the legacy feed means unknown, never "beginner accepted".
    mandatory_section = re.split(r"\b(?:requirements|primary qualifications|must.have|profil recherche|competences requises)\b", description, maxsplit=1)
    requirements = mandatory_section[-1] if len(mandatory_section) > 1 else description
    requirements = without_optional(re.split(r"\b(?:nice.to.have|it is great if|bonus|atouts)\b", requirements, maxsplit=1)[0])
    missing_requirements = [tech for tech in search["gap_terms"] if contains(requirements, tech) and not contains(known, tech)]
    requirement_gap_count = len(missing_requirements)
    notion_gaps = [tech for tech in search["notions"] if contains(requirements, tech) and not contains(evidence, tech)]
    notion_gap_count = len(notion_gaps)
    if missing_requirements:
        gaps.append("Technologies demandées non attestées : " + ", ".join(missing_requirements[:5]))
    if notion_gaps:
        gaps.append("Notions seulement : " + ", ".join(notion_gaps[:4]))
    if rate:
        label = f"{rate[0]} €" if rate[0] == rate[1] else f"{rate[0]} à {rate[1]} €"
        if offer["rate_low"]:
            gaps.append(f"TJM bas : {label} par jour")
        else:
            reasons.append(f"TJM annoncé : {label} par jour")
    if len(missing_requirements) >= 3:
        return result("exclude")
    central, exclusive = central_gaps(title, description, known, search["central_terms"])
    if exclusive:
        gaps.append("Poste centré sur une technologie hors de ton profil : " + ", ".join(exclusive[:3]))
        return result("exclude")
    if central:
        doubt += 20
        gaps.append("Cœur du poste hors de ton profil : " + ", ".join(central[:3]))
    if any(re.search(r"\b" + re.escape(signal) + r"\b", description) for signal in search["specialist_signals"]):
        doubt += 20
        gaps.append("Poste de spécialiste ou de référent : profondeur à vérifier")
    site_kind = contract_kind(offer.get("site_contract") or "")
    if kind == "freelance" and site_kind and site_kind != "freelance":
        doubt += 10
        gaps.append(f"France Travail affiche {offer['site_contract']}, le titre dit freelance : statut et TJM à confirmer")
    if "freelance" in search["contract_types"] and "cdi" not in search["contract_types"]:
        if _BOTH_CONTRACTS.search(description):
            gaps.append("Annonce CDI ou freelance : voie indépendante à confirmer")
        elif _SALARIED_IN_TEXT.search(description) and not _FREELANCE_IN_TEXT.search(description):
            doubt += 25
            gaps.append("Le texte annonce un CDI : statut freelance à confirmer avant de postuler")

    exp = offer.get("experience_min")
    # A range counts for its lower bound: "3 a 5 ans" is reachable with 3 years.
    years_text = re.sub(r"\b(\d{1,2})\s*(?:a|-|/|to)\s*\d{1,2}\s*(" + _YEARS_UNIT + r")\b", r"\1 \2", description)
    explicit_years = [int(value) for groups in re.findall(
        r"\b(?:at least\s+)?(\d{1,2})\+?\s*" + _YEARS_UNIT + r"\s+(?:of\s+|d.\s*)?(?:[a-z-]+\s+){0,3}experience|"
        r"\b(?:at least|minimum(?:\s+de)?|au moins)\s+(\d{1,2})\s*" + _YEARS_UNIT + r"\b|"
        r"\bexperience\s+(?:de\s+|d.au moins\s+|minimum\s+(?:de\s+)?|:\s*)(\d{1,2})\s*" + _YEARS_UNIT + r"\b", years_text)
        for value in groups if value]
    if explicit_years:
        exp = max(exp or 0, max(explicit_years))
        offer["experience_min"] = exp
    ceiling = search["experience_years"]
    if exp and ceiling is not None and exp > ceiling + 2:
        gaps.append(f"{exp:g} ans minimum demandés")
        return result("exclude")
    if exp and ceiling is not None and exp > ceiling:
        # Exceptions to the 3-year ceiling: the years are only a wish and the stack fully matches, or a teaching role.
        if is_trainer:
            reasons.append(f"Exception formateur : {exp:g} ans demandés")
        elif _YEARS_ARE_A_WISH.search(description) and match_count >= min(3, len(search["mastered"]) or 3) and not missing_requirements and not title_missing:
            gaps.append(f"{exp:g} ans souhaités, stack entièrement couverte : à tenter")
        elif exp <= stretch_limit(search) and match_count >= 2 and not missing_requirements and not title_missing:
            # One year above the ceiling, on a stack the profile covers: worth a try, never ranked with the sure ones.
            gaps.append(f"{exp:g} ans demandés : tente ta chance")
        else:
            gaps.append(f"{exp:g} ans minimum demandés")
            return result("exclude")
    if exp and ceiling is not None and exp < ceiling:
        reasons.append(f"Niveau accessible : {exp:g} ans demandés")
    if exp and exp == ceiling:
        reasons.append(f"{exp:g} ans demandés : correspond au profil")
    if not exp:
        gaps.append("Expérience minimale non précisée")
    if source not in _DIRECT_SOURCES:
        gaps.append("Ouverture et conditions à confirmer sur la fiche source")
    if source == "n8n_community":
        gaps.append("Identité du client, budget et ouverture à confirmer")
    if source == "himalayas" and "freelance" in search["contract_types"] and not re.search(r"\b(?:independent contractor|freelancer|freelance|self-employed|b2b|service contract)\b", description):
        gaps.append("Statut indépendant depuis la France à confirmer")
    seniority = offer.get("seniority") or []
    if "Entry-level" in seniority and not exp:
        gaps.remove("Expérience minimale non précisée")
        reasons.append("Niveau débutant indiqué par la source")
    if len(description) < 160:
        gaps.append("Description trop courte pour confirmer l'adéquation")
    if search["blocked_levels"] and not exp:
        level = level_doubt(title, description)
        if level == "several":
            gaps.append("Plusieurs niveaux recherchés : besoin à ton niveau à confirmer")
        elif level == "above":
            doubt += 12
            gaps.append("Profil senior ou confirmé mentionné : niveau à vérifier")
    if (search["require_skill_match"] and not matched) or len(title_missing) >= 2:
        return result("exclude")
    if offer["location_warning"]:
        gaps.append(offer["location_warning"])
    if gaps:
        return result("review")
    return result("priority")
