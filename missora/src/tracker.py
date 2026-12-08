import sqlite3
import os
from datetime import date, datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "applications.db")
DEFAULT_FOLLOW_UP_DELAY_DAYS = 7


def follow_up_delay_days():
    try:
        delay = int(os.environ.get("FOLLOW_UP_DELAY_DAYS", DEFAULT_FOLLOW_UP_DELAY_DAYS))
    except ValueError:
        return DEFAULT_FOLLOW_UP_DELAY_DAYS
    return delay if delay > 0 else DEFAULT_FOLLOW_UP_DELAY_DAYS


def _follow_up_after(sent_at):
    return (date.fromisoformat(sent_at) + timedelta(days=follow_up_delay_days())).isoformat()


def parse_sent_date(value=None):
    """Returns a checked YYYY-MM-DD date. One day of margin covers a user ahead of the server clock."""
    if not value:
        return date.today().isoformat()
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError("Date d'envoi invalide") from None
    if parsed > date.today() + timedelta(days=1):
        raise ValueError("La date d'envoi ne peut pas être dans le futur")
    return parsed.isoformat()


def get_db(db_path=None):
    path = db_path or DB_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            role TEXT NOT NULL,
            track TEXT NOT NULL,
            status TEXT DEFAULT 'to_apply',
            apply_date TEXT,
            follow_up_date TEXT,
            apply_link TEXT,
            notes TEXT,
            output_dir TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(applications)")}
    if "sent_at" not in columns:
        # Older rows only know when documents were generated: their real send date stays unknown,
        # and a reminder computed from generation would be wrong.
        conn.execute("ALTER TABLE applications ADD COLUMN sent_at TEXT")
        conn.execute("UPDATE applications SET follow_up_date = NULL")
    if "followed_up_at" not in columns:
        conn.execute("ALTER TABLE applications ADD COLUMN followed_up_at TEXT")
    if "location" not in columns:
        # Where the offer is: a refusal for location must be visible before sending the next one.
        conn.execute("ALTER TABLE applications ADD COLUMN location TEXT")
    conn.commit()
    return conn


def add_application(company, role, track, output_dir, apply_link="", notes="", location="", db_path=None):
    conn = get_db(db_path)
    now = datetime.now().strftime("%Y-%m-%d")
    cursor = conn.execute(
        "INSERT INTO applications (company, role, track, apply_date, apply_link, notes, output_dir, location) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (company, role, track, now, apply_link, notes, output_dir, location or None),
    )
    conn.commit()
    application_id = cursor.lastrowid
    conn.close()
    return application_id


def replace_generated_application(app_id, company, role, track, output_dir, apply_link="", location="", db_path=None):
    """Keep the same application card when the user revises its documents."""
    conn = get_db(db_path)
    cursor = conn.execute(
        "UPDATE applications SET company = ?, role = ?, track = ?, output_dir = ?, apply_link = ?, location = COALESCE(NULLIF(?, ''), location) WHERE id = ?",
        (company, role, track, output_dir, apply_link, location or "", app_id),
    )
    conn.commit()
    changed = cursor.rowcount
    conn.close()
    if not changed:
        raise ValueError(f"Candidature introuvable : {app_id}")


def get_application(app_id, db_path=None):
    conn = get_db(db_path)
    row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_status(app_id, status, db_path=None):
    """Changes the status and keeps the send and reminder dates consistent with it."""
    current = get_application(app_id, db_path)
    if current is None:
        raise LookupError(f"Candidature introuvable : {app_id}")
    sent_at = current.get("sent_at")
    followed_up_at = current.get("followed_up_at")
    follow_up_date = None
    if status == "to_apply":
        sent_at = followed_up_at = None
    elif status == "applied":
        # Choosing "Postulé" is an explicit statement; a click on the offer link never reaches this.
        sent_at = sent_at or date.today().isoformat()
        followed_up_at = None
        follow_up_date = _follow_up_after(sent_at)
    elif status == "followup" and current.get("status") != "followup":
        followed_up_at = date.today().isoformat()
    conn = get_db(db_path)
    conn.execute(
        "UPDATE applications SET status = ?, sent_at = ?, followed_up_at = ?, follow_up_date = ? WHERE id = ?",
        (status, sent_at, followed_up_at, follow_up_date, app_id),
    )
    conn.commit()
    conn.close()
    return get_application(app_id, db_path)


def mark_sent(app_id, sent_at=None, db_path=None):
    """Records the real send date. A later stage keeps its status, only the date is corrected."""
    sent_at = parse_sent_date(sent_at)
    current = get_application(app_id, db_path)
    if current is None:
        raise LookupError(f"Candidature introuvable : {app_id}")
    waiting = (current.get("status") or "to_apply") in ("to_apply", "applied")
    conn = get_db(db_path)
    conn.execute(
        "UPDATE applications SET status = ?, sent_at = ?, follow_up_date = ? WHERE id = ?",
        ("applied" if waiting else current["status"], sent_at, _follow_up_after(sent_at) if waiting else None, app_id),
    )
    conn.commit()
    conn.close()
    return get_application(app_id, db_path)


def record_sent_application(company, role, apply_link="", sent_at=None, track="tech", location="", db_path=None):
    """Tracks an application sent with no generated document, reusing the card of the same offer."""
    sent_at = parse_sent_date(sent_at)
    conn = get_db(db_path)
    existing = conn.execute(
        "SELECT id FROM applications WHERE apply_link = ? AND apply_link != '' ORDER BY id DESC LIMIT 1",
        (apply_link,),
    ).fetchone()
    if existing:
        if location:
            conn.execute("UPDATE applications SET location = COALESCE(location, ?) WHERE id = ?", (location, existing["id"]))
            conn.commit()
        conn.close()
        return mark_sent(existing["id"], sent_at, db_path)
    cursor = conn.execute(
        "INSERT INTO applications (company, role, track, status, sent_at, follow_up_date, apply_link, location) VALUES (?, ?, ?, 'applied', ?, ?, ?, ?)",
        (company, role, track, sent_at, _follow_up_after(sent_at), apply_link, location or None),
    )
    conn.commit()
    application_id = cursor.lastrowid
    conn.close()
    return get_application(application_id, db_path)


def update_notes(app_id, notes, db_path=None):
    conn = get_db(db_path)
    conn.execute("UPDATE applications SET notes = ? WHERE id = ?", (notes, app_id))
    conn.commit()
    conn.close()


def list_applications(status=None, track=None, db_path=None):
    conn = get_db(db_path)
    query = "SELECT * FROM applications WHERE 1=1"
    params = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if track:
        query += " AND track = ?"
        params.append(track)
    query += " ORDER BY created_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def fill_locations(offers, db_path=None):
    """Copies the location of scanned offers onto applications that lack one, matched by link."""
    by_link = {}
    for offer in offers:
        for key in ("url", "source_url", "apply_url"):
            if offer.get(key) and offer.get("location"):
                by_link.setdefault(offer[key], offer["location"])
    conn = get_db(db_path)
    rows = conn.execute("SELECT id, apply_link FROM applications WHERE (location IS NULL OR location = '') AND apply_link != ''").fetchall()
    filled = 0
    for row in rows:
        if row["apply_link"] in by_link:
            conn.execute("UPDATE applications SET location = ? WHERE id = ?", (by_link[row["apply_link"]], row["id"]))
            filled += 1
    conn.commit()
    conn.close()
    return filled
