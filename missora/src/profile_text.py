"""Targeted edits of profile facts; never accept arbitrary JSON paths.

Scalar paths: profile/<field>, experiences/<id>/<field>, education/<id>/<field>,
title/<react|java|general>, summary/<focus>, skills/<existing category>,
skills/<existing category>/category (rename), languages/<index>/<lang|level>.
Only experiences/<id>/bullets/<index> accepts insert/delete/move as well as set.
A move's integer value is its final zero-based position; insert accepts len(list).
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from uuid import uuid4

from src.generator import load_truth

_write_lock = threading.RLock()
FOCUSES = {"react", "java", "general"}


class ProfileConflict(ValueError):
    pass


def truth_revision(truth):
    return hashlib.sha256(json.dumps(truth, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def plain_text(value, limit):
    if not isinstance(value, str):
        raise ValueError("Le texte doit être une chaîne de caractères.")
    if any(not char.isprintable() and not char.isspace() for char in value) or re.search(r"<[^>]*>", value):
        raise ValueError("Utilise uniquement du texte brut imprimable.")
    value = " ".join(value.split())
    if not value or len(value) > limit:
        raise ValueError(f"Le texte doit contenir entre 1 et {limit} caractères.")
    return value


def header_source(truth, focus, field):
    """Resolve exactly the nonempty source rendered by the visual editor."""
    preferences = truth.get("document_preferences", {})
    focused = preferences.get("fr_header_by_focus", {}).get(focus, {}) if focus != "general" else {}
    if focused.get(field):
        return focused, field
    header = preferences.get("fr_header", {})
    if header.get(field):
        return header, field
    if field == "summary":
        return truth.setdefault("summaries", {}), "tech"
    return truth.setdefault("profile", {}), "current_title"


def _record(truth, kind, identifier):
    if not isinstance(identifier, str):
        raise ValueError("Identifiant invalide.")
    matches = [item for item in truth.get(kind, []) if item.get("id") == identifier]
    if len(matches) != 1:
        raise ValueError("Identifiant inconnu ou ambigu.")
    return matches[0]


def _index(index, length, insert=False):
    if type(index) is not int or not 0 <= index < length + int(insert):
        raise ValueError("Position de réalisation invalide.")
    return index


def _bullets(record, operation, index):
    pool = record.setdefault("bullets_pool", {})
    tech = pool.setdefault("tech", [])
    action = operation["op"]
    _index(index, len(tech), action == "insert")
    consulting = pool.get("consulting", [])
    previous = tech[index] if action != "insert" else None
    if action in {"set", "insert"}:
        value = plain_text(operation.get("value"), 300)
        if action == "set":
            tech[index] = value
            # Match exact facts, never a loosely similar consulting claim.
            if "consulting" in pool:
                pool["consulting"] = [value if item == previous else item for item in consulting]
        else:
            tech.insert(index, value)
    elif action == "delete":
        if len(tech) <= 1:
            raise ValueError("Garde au moins une réalisation par expérience.")
        tech.pop(index)
        if "consulting" in pool:
            pool["consulting"] = [item for item in consulting if item != previous]
    elif action == "move":
        destination = _index(operation.get("value"), len(tech))
        # Move matching consulting facts past the same crossed facts, leaving
        # consulting-only achievements intact and in their relative order.
        crossed = tech[index + 1:destination + 1] if destination > index else tech[destination:index]
        if previous in consulting:
            anchors = [item for item in crossed if item in consulting and item != previous]
            if anchors:
                moving = [item for item in consulting if item == previous]
                remaining = [item for item in consulting if item != previous]
                anchor = anchors[-1] if destination > index else anchors[0]
                target = remaining.index(anchor) + int(destination > index)
                pool["consulting"] = remaining[:target] + moving + remaining[target:]
        tech.insert(destination, tech.pop(index))


def apply_text_operations(truth, operations):
    if not isinstance(operations, list) or not 1 <= len(operations) <= 500:
        raise ValueError("Envoie une liste de 1 à 500 modifications ciblées.")
    result = copy.deepcopy(truth)
    for operation in operations:
        if not isinstance(operation, dict) or set(operation) - {"op", "path", "value"}:
            raise ValueError("Opération invalide.")
        action, path = operation.get("op"), operation.get("path")
        if not isinstance(action, str) or action not in {"set", "insert", "delete", "move"} or not isinstance(path, list):
            raise ValueError("Opération ou chemin invalide.")
        if not path or not all(type(part) in {str, int} for part in path):
            raise ValueError("Chemin non autorisé.")
        if len(path) == 4 and path[0] == "experiences" and path[2] == "bullets":
            _bullets(_record(result, "experiences", path[1]), operation, path[3])
            continue
        if action != "set":
            raise ValueError("Cette opération est réservée aux réalisations.")
        target = key = None
        limit = 120
        if len(path) == 3 and path[0] in {"experiences", "education"}:
            kind, identifier, field = path
            fields = {"company", "title", "location", "date_start", "date_end"} if kind == "experiences" else {"school", "school_short", "degree", "location", "date_start", "date_end"}
            if field in fields:
                record = _record(result, kind, identifier)
                target, key = (record.setdefault("titles", {}), "tech") if field == "title" else (record, field)
                limit = 60 if field in {"date_start", "date_end"} else 120
        elif len(path) == 2 and path[0] in {"title", "summary"} and path[1] in FOCUSES:
            target, key = header_source(result, path[1], path[0])
            limit = 600 if path[0] == "summary" else 120
        elif len(path) == 2 and path[0] == "profile" and path[1] in {"name", "phone", "email", "location", "linkedin"}:
            target, key = result.setdefault("profile", {}), path[1]
        elif len(path) in {2, 3} and path[0] == "skills":
            skills = result.get("skills", {}).get("tech", {})
            category = path[1]
            if category not in skills:
                raise ValueError("Catégorie inconnue.")
            if len(path) == 2:
                target, key, limit = skills, category, 600
            elif path[2] == "category":
                name = plain_text(operation.get("value"), 60)
                if name != category and name in skills:
                    raise ValueError("Cette catégorie existe déjà.")
                result["skills"]["tech"] = {name if label == category else label: value for label, value in skills.items()}
                continue
        elif len(path) == 3 and path[0] == "languages" and path[2] in {"lang", "level"}:
            languages = result.get("profile", {}).get("languages", [])
            index = _index(path[1], len(languages))
            target, key, limit = languages[index], path[2], 60
        if target is None:
            raise ValueError("Chemin non autorisé.")
        target[key] = plain_text(operation.get("value"), limit)
    return result


def save_profile_text(user_dir, operations, expected_revision=None):
    """Validate everything before backing up or writing, then replace atomically."""
    with _write_lock:
        path = Path(user_dir) / "truth.json"
        truth = load_truth(str(user_dir))
        if expected_revision is not None and expected_revision != truth_revision(truth):
            raise ProfileConflict("Ton profil a changé ailleurs. Recharge la page avant d’enregistrer ; ton brouillon reste sur cet appareil.")
        updated = apply_text_operations(truth, operations)
        backups = path.parent / "backups"
        backups.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        shutil.copy2(path, backups / f"truth-{stamp}-{uuid4().hex[:8]}.json")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".truth-", suffix=".tmp", delete=False) as handle:
                temporary = handle.name
                json.dump(updated, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
        return updated
