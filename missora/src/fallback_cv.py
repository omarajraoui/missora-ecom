"""A CV and a short letter built without any model, so a failed model never blocks an application.

Everything comes from truth.json: the achievements are verbatim bullets chosen by
their overlap with the offer, the title and summary are the profile's own React,
Java or general versions, and the letter reuses the proof-based message.
"""
import re

from src.document_quality import TECHNOLOGIES, contains, select_bullets, experience_bullet_count

# Why the last model call failed, shown to the user instead of a bare "failed".
last_failure = {"reason": ""}


def note_failure(reason):
    last_failure["reason"] = str(reason)[:200]


def failure_reason():
    reason = last_failure["reason"]
    if re.search(r"budget mensuel", reason, re.I):
        return "le budget mensuel du modèle est atteint (LLM_MONTHLY_BUDGET_USD)"
    if re.search(r"désactivés", reason, re.I):
        return "les appels au modèle sont désactivés (LLM_ENABLED=0)"
    if re.search(r"401|403|refus|invalid.?api.?key|unauthori", reason, re.I):
        return "la clé du modèle est refusée : vérifie ANTHROPIC_API_KEY (ou LLM_API_KEY) dans .env"
    if re.search(r"non configuré|not set|ANTHROPIC_API_KEY", reason, re.I):
        return "aucun modèle n'est configuré : ajoute ta clé ANTHROPIC_API_KEY dans .env"
    if reason:
        return "le modèle n'a pas répondu correctement (" + reason[:120] + ")"
    return "le modèle n'a pas produit de candidature valide"


def _focus(offer):
    text = (offer.get("title") or "") + " " + (offer.get("description") or "")[:600]
    if re.search(r"\breact", text, re.I) and not re.search(r"react[\s-]*native", text, re.I):
        return "react"
    if re.search(r"\b(java|spring)\b", text, re.I):
        return "java"
    return "general"


def build_inspo(offer, truth):
    """The same structure as a model-written application, from the profile only."""
    from src.application_message import factual_message
    from src.profile_language import document_language, localize_truth
    from src.search_profile import load_search_profile
    from src.generation_context import data_dir
    language = document_language(offer)
    # Same words as the profile the documents are checked against: the translated one for an English offer.
    truth = localize_truth(truth, language)
    search = load_search_profile(str(data_dir()))
    candidate = {key: search.get(key) for key in ('available_from', 'mobility')}
    focus = _focus(offer)
    preferences = truth.get("document_preferences", {})
    # The tuned headers are French; an English document takes the translated profile's title and summary.
    header = {} if language == "en" else preferences.get("fr_header_by_focus", {}).get(focus) or preferences.get("fr_header") or {}
    job = (offer.get("title") or "") + " " + (offer.get("description") or "")
    keywords = [tech for tech in TECHNOLOGIES if contains(job, tech)][:8]
    if focus == "react" and "React" not in keywords:
        keywords.insert(0, "React")
    if focus == "java" and "Java" not in keywords:
        keywords.insert(0, "Java")
    experiences = [{"id": exp["id"], "bullets": select_bullets(exp, offer, experience_bullet_count(truth, index))}
                   for index, exp in enumerate(truth.get("experiences", [])) if exp.get("bullets_pool", {}).get("tech")]
    message = factual_message(offer, truth, language, candidate)
    # The letter is the message without greeting and signature, then a closing line.
    paragraphs = [part.strip() for part in message.split("\n\n")[1:-1] if part.strip()]
    from src.employment import is_salaried
    closing = (("I would be glad to discuss this position with you." if language == 'en' else "Je serais ravi d'échanger avec vous sur ce poste.")
               if is_salaried(offer) else ("I would be glad to discuss this assignment with you." if language == "en"
               else "Je serais ravi d'échanger avec vous sur cette mission."))
    company = offer.get("company") or "Client non communiqué"
    return {
        "analysis": {
            "track": "tech", "keywords": keywords, "seniority": "mid", "tone": "esn",
            "contract": offer.get('contract') or offer.get('contract_type') or '',
            "title_suggestion": header.get("title") or truth.get("profile", {}).get("current_title", ""),
            "adapted_summary": header.get("summary") or truth.get("summaries", {}).get("tech", ""),
            "company_name": company, "offer_location": offer.get("location", ""), "company_address": "",
        },
        "adapted_bullets": {"experiences": experiences},
        "letter": {"company_name": company, "company_address": "", "position": offer.get("title", ""),
                   "body": "\n\n".join(paragraphs + [closing])},
        "_fallback": True,
        "_validation_warnings": ["CV préparé sans modèle : réalisations et résumé repris tels quels de ton profil, lettre courte."],
    }
