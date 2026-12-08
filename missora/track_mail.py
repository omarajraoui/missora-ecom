"""Applies application emails to the tracker.

usage: python track_mail.py messages.json [--db data/applications.db] [--dry-run]

messages.json is a list of {id, sender, sender_name, date, subject, body|snippet}.
"""
import argparse
import json
import os
import shutil
import tempfile

from src.mail_tracking import sync_messages


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("messages")
    parser.add_argument("--db", default=os.path.join("data", "applications.db"))
    parser.add_argument("--offers", default=os.path.join("data", "scan_results.json"))
    parser.add_argument("--dry-run", action="store_true", help="work on a copy and print the result")
    args = parser.parse_args()

    with open(args.messages, encoding="utf-8") as handle:
        messages = json.load(handle)
    offers = []
    if os.path.exists(args.offers):
        with open(args.offers, encoding="utf-8") as handle:
            data = json.load(handle)
        offers = data if isinstance(data, list) else data.get("offers", [])

    db = args.db
    scratch = None
    if args.dry_run:
        scratch = tempfile.mkdtemp()
        db = os.path.join(scratch, "applications.db")
        if os.path.exists(args.db):
            shutil.copy(args.db, db)
    summary = sync_messages(messages, db_path=db, offers=offers)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if scratch:
        from src.tracker import list_applications
        for app in list_applications(db_path=db):
            print(f"{app['status']:9} {app['sent_at']}  {app['company']} · {app['role']}  {app['apply_link'] or '(pas de lien)'}")
        shutil.rmtree(scratch)


if __name__ == "__main__":
    main()
