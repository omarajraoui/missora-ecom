"""A monthly spending cap for model calls that cannot be crossed, even by parallel requests.

Before each call, the worst-case cost of the call is reserved inside one SQLite
transaction: spent + reserved + this call must stay within the budget, or no call
is made. After the call, the reservation is replaced by the real cost from the
usage the provider returns. A call whose outcome is unknown keeps its reservation.
"""
import math
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# US dollars per million tokens (input, output), from the provider's published prices.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}
# Haiku 5.5 bills prompts above 100K input tokens at a higher rate: never reserve below it.
LONG_PROMPT_PRICES = {"claude-haiku-5-5": (0.50, 2.50)}
_lock = threading.Lock()


class BudgetExceeded(RuntimeError):
    pass


class ModelDisabled(RuntimeError):
    pass


def _db_path():
    root = Path(os.getenv("LLM_BUDGET_DIR") or Path(__file__).resolve().parents[1] / "data" / ".llm")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root / "budget.sqlite"


@contextmanager
def _db():
    connection = sqlite3.connect(_db_path(), timeout=15, isolation_level=None)
    try:
        connection.execute("""CREATE TABLE IF NOT EXISTS calls (
            id TEXT PRIMARY KEY, month TEXT, model TEXT, purpose TEXT,
            reserved REAL, cost REAL, status TEXT, input_tokens INTEGER, output_tokens INTEGER, created REAL)""")
        # Migrate the original ledger in place; historical owner calls belong to local.
        columns = {row[1] for row in connection.execute('PRAGMA table_info(calls)')}
        if 'client_id' not in columns:
            connection.execute('BEGIN IMMEDIATE')
            if 'client_id' not in {row[1] for row in connection.execute('PRAGMA table_info(calls)')}:
                connection.execute("ALTER TABLE calls ADD COLUMN client_id TEXT NOT NULL DEFAULT 'local'")
            connection.execute('COMMIT')
        yield connection
    finally:
        connection.close()


def month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def monthly_budget():
    try:
        value = float(os.getenv("LLM_MONTHLY_BUDGET_USD", "5"))
        return max(0.0, value) if math.isfinite(value) else 0.0
    except ValueError:
        return 0.0


def user_monthly_budget():
    try:
        value = float(os.getenv('LLM_USER_MONTHLY_BUDGET_USD', '2'))
        return max(0.0, value) if math.isfinite(value) else 0.0
    except ValueError:
        return 0.0


def rates_for(model):
    # Optional provider prices, keyed by exact model name, in USD per million tokens.
    try:
        configured = json.loads(os.getenv('LLM_MODEL_PRICES_JSON', '{}'))
        rates = configured.get(model, PRICES.get(model))
        if (not isinstance(rates, (list, tuple)) or len(rates) != 2
                or any(isinstance(rate, bool) or not isinstance(rate, (int, float))
                       or not math.isfinite(rate) or rate < 0 for rate in rates)):
            raise ValueError()
        return rates
    except (ValueError, TypeError, AttributeError):
        raise ModelDisabled(f'Tarif inconnu ou invalide pour {model} : appel refusé.')


def enabled():
    return os.getenv("LLM_ENABLED", "1").lower() not in ("0", "false", "no", "off")


def price(model, input_tokens, output_tokens):
    rates = rates_for(model)
    if input_tokens > 100_000 and model in LONG_PROMPT_PRICES:
        rates = LONG_PROMPT_PRICES[model]
    return (input_tokens * rates[0] + output_tokens * rates[1]) / 1_000_000


def worst_case(model, prompt_chars, max_tokens):
    """An upper bound: one token per character of prompt is far above real French tokenization."""
    return price(model, max(prompt_chars, 1) + 2_000, max_tokens)


def reserve(model, purpose, prompt_chars, max_tokens, client_id=None):
    """Reserves the worst-case cost or refuses the call. Returns the reservation id."""
    if not enabled():
        raise ModelDisabled("Appels au modèle désactivés (LLM_ENABLED=0).")
    from src.generation_context import client_id as current_client
    client_id = client_id or current_client()
    cost = worst_case(model, prompt_chars, max_tokens)
    budget = monthly_budget()
    call_id = uuid.uuid4().hex
    with _lock, _db() as db:
        db.execute("BEGIN IMMEDIATE")
        used = db.execute("SELECT COALESCE(SUM(CASE WHEN status = 'done' THEN cost ELSE reserved END), 0) FROM calls WHERE month = ?",
                          (month(),)).fetchone()[0]
        if used + cost > budget:
            db.execute("ROLLBACK")
            raise BudgetExceeded(f"Budget mensuel du modèle atteint ({used:.3f} $ sur {budget:.2f} $).")
        user_used = db.execute("SELECT COALESCE(SUM(CASE WHEN status = 'done' THEN cost ELSE reserved END), 0) FROM calls WHERE month = ? AND client_id = ?",
                               (month(), client_id)).fetchone()[0]
        # The owner's workspace is bounded by the global cap only; each client has its own share.
        if client_id != 'local' and user_used + cost > user_monthly_budget():
            db.execute('ROLLBACK')
            raise BudgetExceeded(f'Budget mensuel de ton espace atteint ({user_used:.3f} $ sur {user_monthly_budget():.2f} $).')
        db.execute("INSERT INTO calls (id, month, model, purpose, reserved, cost, status, input_tokens, output_tokens, created, client_id) VALUES (?, ?, ?, ?, ?, NULL, 'reserved', NULL, NULL, ?, ?)",
                   (call_id, month(), model, purpose, cost, time.time(), client_id))
        db.execute("COMMIT")
    return call_id


def settle(call_id, model, input_tokens, output_tokens):
    """Replaces the reservation by the real cost of a call that returned."""
    cost = price(model, input_tokens, output_tokens)
    with _lock, _db() as db:
        db.execute("UPDATE calls SET cost = ?, status = 'done', input_tokens = ?, output_tokens = ? WHERE id = ?",
                   (cost, input_tokens, output_tokens, call_id))
    return cost


def release(call_id):
    """Frees a reservation only when the provider certainly did not bill (it refused before generating)."""
    with _lock, _db() as db:
        db.execute("UPDATE calls SET cost = 0, status = 'done' WHERE id = ? AND status = 'reserved'", (call_id,))


def summary(client_id=None):
    where = 'month = ?' + (' AND client_id = ?' if client_id is not None else '')
    params = (month(), client_id) if client_id is not None else (month(),)
    with _db() as db:
        spent, reserved, calls = db.execute(
            "SELECT COALESCE(SUM(CASE WHEN status = 'done' THEN cost END), 0), "
            "COALESCE(SUM(CASE WHEN status = 'reserved' THEN reserved END), 0), COUNT(*) FROM calls WHERE " + where,
            params).fetchone()
    return {"month": month(), "spent_usd": round(spent, 4), "reserved_usd": round(reserved, 4),
            "budget_usd": monthly_budget() if client_id is None else user_monthly_budget(), "calls": calls, "enabled": enabled()}
