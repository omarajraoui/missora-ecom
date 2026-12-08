"""Turns application emails into tracker updates.

An email is data, never an instruction: only its sender, subject, date and a
few known sentences are read, and the result is a status change on a card.
"""
import re
import unicodedata
from datetime import date, datetime

from src.tracker import get_db, _follow_up_after

# A receipt often warns that silence means refusal; that sentence is not a refusal.
_CONDITIONAL = re.compile(
    r"[^.!?\n]*(sans (?:retour|réponse|nouvelles)|si vous n.avez pas|en l.absence de|without hearing|if you do not hear)[^.!?\n]*[.!?]?",
    re.I,
)
_REJECTED = re.compile(
    r"n.a pas été retenue?|pas été retenu|ne (?:pas |pouvons pas )?(?:pouvoir )?donner (?:une )?suite"
    r"|au regret de vous informer|malheureusement|nous ne poursuivrons pas"
    r"|unfortunately|not (?:to )?(?:move|moving) forward|decided to proceed with other",
    re.I,
)
_RECEIVED = re.compile(
    r"(?:bien reçu|avons reçu|a bien été (?:envoyée|transmise|reçue)|candidature bien reçue|thank(?:s| you) for applying|merci d.avoir postulé)",
    re.I,
)
_ROLE_PATTERNS = [
    re.compile(r"mission « ?(.+?) ?»", re.I),
    re.compile(r"(?:pour le poste|au poste|à l.annonce|pour l.offre)\s*(?:de |d.)?\s*[«\"“]\s*(.+?)\s*[»\"”]", re.I),
    re.compile(r"(?:pour le poste|au poste)\s+(?:de |d.)?(.+?)(?:\s+\(ID|\s+et (?:vous|nous|tenons|sommes)| que nous|\.\s|,\s|$)", re.I),
    re.compile(r"pour être (.+?) et nous", re.I),
    re.compile(r"référence [^,]+, (.+?)\.", re.I),
    re.compile(r"applying (?:to|for) the (.+?) (?:role|position)", re.I),
]
_GENERIC_SENDERS = re.compile(r"^(no.?reply|ne.pas.r[ée]pondre|notifications?|recrutement|recruitment|jobs|careers|rh|hr|équipe rh.*)$", re.I)
_PLATFORM_DOMAINS = ("teamtailor-mail.com", "smartrecruiters.com", "taleez.com", "welcomekit.co", "hellowork.com", "recruiterflowmail.com", "lever.co", "greenhouse.io", "workablemail.com")


def normalize(text):
    text = unicodedata.normalize("NFKD", (text or "").lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\(?\b[hfx]\s*/\s*[hfx](?:\s*/\s*[hfx])?\b\)?", " ", text)
    return " ".join(re.findall(r"[a-z0-9+#]+", text))


def same_company(a, b):
    a, b = normalize(a), normalize(b)
    if not a or not b:
        return True  # an unknown side cannot contradict the other
    compact_a, compact_b = a.replace(" ", ""), b.replace(" ", "")
    return compact_a in compact_b or compact_b in compact_a or bool(set(a.split()) & set(b.split()) - {"france", "group", "groupe", "sas", "consulting"})


def same_role(a, b):
    a, b = normalize(a), normalize(b)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    return len(shorter) >= 12 and longer.startswith(shorter)


def _plain(text):
    text = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", " ", text or "")   # linked images
    return re.sub(r"\s+", " ", text.replace("&#39;", "'").replace("&quot;", '"').replace("&amp;", "&")).strip()


def _day(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return date.today().isoformat()


def _company_from_sender(message, body):
    name = (message.get("sender_name") or "").strip()
    address = (message.get("sender") or "").lower()
    if " - " in name:
        name = name.rsplit(" - ", 1)[1]
    elif re.search(r" de [A-Z]", name):
        name = re.split(r" de (?=[A-Z])", name)[-1]
    if name and not _GENERIC_SENDERS.match(name) and normalize(name) not in ("free work", "meteojob", "lehibou"):
        return name.strip()
    match = re.search(r"\bchez ([A-Z][\w&.' -]{1,40}?)(?: pour| -|$)", message.get("subject") or "")
    if match:
        return match.group(1).strip()
    match = re.search(r"intérêt (?:que vous portez |)(?:pour|à) ([A-Z][\w&.' -]{1,40}?)[.!,]", body)
    if match:
        return match.group(1).strip()
    domain = address.split("@")[-1]
    if not any(domain.endswith(p) for p in _PLATFORM_DOMAINS):
        parts = domain.split(".")
        return parts[-2].capitalize() if len(parts) >= 2 else ""
    return ""


def _role_from(body, subject):
    for pattern in _ROLE_PATTERNS:
        match = pattern.search(body)
        if match:
            return match.group(1).strip(" .«»\"")
    subject = (subject or "").replace("\u200b", "")
    match = (re.search(r"chez [^-]+ - (.+)$", subject)
             or re.search(r"(?:candidature (?:bien reçue )?(?:pour (?:le poste (?:de )?|être )?|au poste (?:de )?)|postulé à )(?:J\d+\s+)?(.+)$", subject, re.I))
    return match.group(1).strip(" \"«»") if match and len(match.group(1)) > 5 else ""


def classify(message):
    """Returns the application event an email reports, or None for any other email."""
    sender = (message.get("sender") or "").lower()
    subject = (message.get("subject") or "").strip()
    body = _plain(message.get("body") or message.get("snippet") or "")
    received = _day(message.get("date"))
    event = {"message_id": message.get("id"), "received": received, "url": "", "company": "", "role": "", "sent_at": received}

    if sender.endswith("@free-work.com") and subject.startswith("Confirmation de votre candidature"):
        match = re.search(r"transmise à (?:\[(.+?)\]\([^)]*\)|(.+?)) le (\d\d)/(\d\d)/(\d{4})", body)
        offer = re.search(r"\[\s*(.+?)\s*\]\((https://www\.free-work\.com/[^?)\s]*/job-[^?)\s]+)", body)
        event.update(kind="sent", source="freework", role=subject[len("Confirmation de votre candidature"):].strip())
        if match:
            event["company"] = (match.group(1) or match.group(2)).strip()
            event["sent_at"] = f"{match.group(5)}-{match.group(4)}-{match.group(3)}"
        if offer:
            event["url"] = offer.group(2)
        return event

    if sender.endswith("@meteojob.com"):
        match = re.search(r"envoyée à (.+?) pour le poste de \"(.+?)\"", subject)
        if not match:
            return None
        event.update(kind="sent", source="meteojob", company=match.group(1).strip(), role=match.group(2).strip())
        return event

    unconditional = _CONDITIONAL.sub(" ", body)
    if _REJECTED.search(unconditional) and re.search(r"candidature|application|profil", body + subject, re.I):
        kind = "rejected"
    elif _RECEIVED.search(body + " " + subject) and re.search(r"candidature|application|postul", body + subject, re.I):
        kind = "acknowledged"
    else:
        return None
    reason = re.search(r"Raison du refus[^:]*: (.+?)(?: Mission concernée|$)", body)
    event.update(kind=kind, source="email", company=_company_from_sender(message, body), role=_role_from(body, subject))
    if reason:
        event["reason"] = reason.group(1).strip()[:200]
    return event


_STAGE = {"to_apply": 0, "applied": 1, "followup": 2, "interview": 3, "offer": 4, "rejected": 5}


def _find(conn, event):
    if event.get("url"):
        row = conn.execute("SELECT * FROM applications WHERE apply_link = ?", (event["url"],)).fetchone()
        if row:
            return row
    candidates = [row for row in conn.execute("SELECT * FROM applications ORDER BY id DESC")
                  if same_role(row["role"], event.get("role")) and same_company(row["company"], event.get("company"))]
    return candidates[0] if candidates else None


def _offer_link(event, offers):
    for offer in offers or []:
        # Filling a link needs the exact title: a prefix may be another mission.
        if normalize(offer.get("title")) == normalize(event.get("role")) and same_company(offer.get("company"), event.get("company")):
            return offer.get("url") or ""
    return ""


def sync_messages(messages, db_path=None, offers=None):
    """Applies each new application email once; returns what changed and what stayed unmatched."""
    conn = get_db(db_path)
    conn.execute("CREATE TABLE IF NOT EXISTS mail_events (message_id TEXT PRIMARY KEY, application_id INTEGER, kind TEXT, received TEXT)")
    summary = {"created": [], "updated": [], "unchanged": 0, "ignored": 0, "unmatched": []}
    dated = [(str(m.get("date") or ""), classify(m)) for m in messages]
    events = [event for _, event in sorted(dated, key=lambda pair: pair[0]) if event]
    summary["ignored"] = len(messages) - len(events)
    for event in events:
        if event["message_id"] and conn.execute("SELECT 1 FROM mail_events WHERE message_id = ?", (event["message_id"],)).fetchone():
            summary["unchanged"] += 1
            continue
        row = _find(conn, event)
        label = f"{event.get('company') or '?'} · {event.get('role') or '?'}"
        note = {"sent": "candidature confirmée", "acknowledged": "accusé de réception", "rejected": "refus"}[event["kind"]]
        note = f"Gmail {event['received']} : {note}" + (f" ({event['reason']})" if event.get("reason") else "")
        if row is None:
            if event["kind"] == "rejected" and not event.get("role"):
                summary["unmatched"].append(label)
                continue
            status = "rejected" if event["kind"] == "rejected" else "applied"
            link = event.get("url") or _offer_link(event, offers)
            cursor = conn.execute(
                "INSERT INTO applications (company, role, track, status, sent_at, follow_up_date, apply_link, notes) VALUES (?, ?, 'tech', ?, ?, ?, ?, ?)",
                (event.get("company") or "Client non communiqué", event.get("role") or "Poste non précisé", status,
                 event["sent_at"], _follow_up_after(event["sent_at"]) if status == "applied" else None, link, note),
            )
            app_id = cursor.lastrowid
            summary["created"].append(label)
        else:
            app_id = row["id"]
            current = row["status"] or "to_apply"
            status, sent_at, follow_up = current, row["sent_at"], row["follow_up_date"]
            if event["kind"] == "rejected" and current != "offer":
                status, follow_up = "rejected", None
            elif _STAGE[current] < _STAGE["applied"]:
                status, sent_at = "applied", event["sent_at"]
                follow_up = _follow_up_after(sent_at)
            sent_at = sent_at or event["sent_at"]
            notes = "\n".join(filter(None, [row["notes"], note]))
            link = row["apply_link"] or event.get("url") or _offer_link(event, offers)
            conn.execute("UPDATE applications SET status = ?, sent_at = ?, follow_up_date = ?, notes = ?, apply_link = ? WHERE id = ?",
                         (status, sent_at, follow_up, notes, link, app_id))
            summary["updated"].append(f"{label} → {status}")
        conn.execute("INSERT OR IGNORE INTO mail_events VALUES (?, ?, ?, ?)", (event["message_id"], app_id, event["kind"], event["received"]))
    conn.commit()
    conn.close()
    return summary
