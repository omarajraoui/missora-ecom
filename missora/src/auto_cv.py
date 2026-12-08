"""Prepares the adapted CV of the offers worth sending, right after a scan.

Only the light pipeline runs here (a hosted model such as Qwen on Scaleway, or
Ollama): the model writes the title, summary and letter, the achievements are
taken verbatim from truth.json and every document is checked before use.
"""
import os
from concurrent.futures import ThreadPoolExecutor

from src.local_llm import uses_light_pipeline
from src.opportunity_fit import offer_order_key

SEND_VERDICTS = ("go", "prep")


def enabled():
    """On when a light provider is set, unless AUTO_CV=0 turns it off."""
    return uses_light_pipeline() and os.getenv("AUTO_CV", "1").lower() not in ("0", "false", "no")


def pick_offers(offers, already_tracked, limit):
    """The best offers to send that have no application card yet."""
    candidates = [offer for offer in offers if offer.get("verdict") in SEND_VERDICTS
                  and offer.get("url") and offer["url"] not in already_tracked]
    return sorted(candidates, key=offer_order_key)[:limit]


def prepare_cvs(offers, data_dir=None, limit=None, workers=2, generate=None, log=print):
    """Generates the CVs in parallel (two at a time: LaTeX is the heavy part on a 4 GB machine)."""
    if not enabled():
        return {"skipped": "aucun modèle configuré pour la génération automatique"}
    from src.tracker import list_applications
    db_path = os.path.join(data_dir, "applications.db") if data_dir else None
    tracked = {app.get("apply_link") for app in list_applications(db_path=db_path) if app.get("apply_link")}
    chosen = pick_offers(offers, tracked, limit or int(os.getenv("AUTO_CV_MAX", "6")))
    if generate is None:
        from src.generator import generate_for_offer as generate
    done, failed = [], []

    def run(offer):
        try:
            generate(offer, data_dir)
            done.append(offer["url"])
            log(f"  [cv] prêt : {offer.get('company') or '?'} · {offer.get('title', '')[:60]}")
        except Exception as error:  # one failed offer must not stop the others
            failed.append(offer["url"])
            log(f"  [cv] échec : {offer.get('title', '')[:60]} ({type(error).__name__}: {str(error)[:120]})")

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(run, chosen))
    return {"prepared": len(done), "failed": len(failed), "considered": len(chosen)}
