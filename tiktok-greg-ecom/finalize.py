"""Fill missing metadata from list.txt and rebuild the combined Markdown file."""
import json, os
BASE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(BASE, "transcripts")
listing = {}
for line in open(os.path.join(BASE, "list.txt")):
    parts = line.rstrip("\n").split("|", 3)
    if len(parts) == 4:
        listing[parts[0]] = {"date": parts[1], "duration": int(float(parts[2])) if parts[2] not in ("", "NA") else None, "title": parts[3]}
records = []
for name in os.listdir(OUT):
    if not name.endswith(".json"): continue
    path = os.path.join(OUT, name); r = json.load(open(path)); known = listing.get(r["id"], {})
    changed = False
    for key, value in (("date", known.get("date")), ("duration", known.get("duration")), ("description", known.get("title"))):
        if not r.get(key) and value:
            r[key] = value; changed = True
    if changed: json.dump(r, open(path, "w"), ensure_ascii=False, indent=1)
    records.append(r)
records.sort(key=lambda r: r.get("date") or "")
with open(os.path.join(BASE, "greg_ecom_transcriptions.md"), "w") as f:
    f.write(f"# Transcriptions @greg.ecom ({len(records)}/{len(listing)} vidéos)\n\nSous-titres automatiques de TikTok, ou transcription Whisper quand il n.y en a pas : les chiffres et les noms peuvent contenir des erreurs. Usage personnel.\n\n")
    for r in records:
        d = r.get("date") or "????????"; title = (r.get("description") or "").splitlines()[0][:90] if r.get("description") else ""
        views = f" · {r['views']} vues" if r.get("views") is not None else ""
        f.write(f"## {d[:4]}-{d[4:6]}-{d[6:]} · {title}\n\n{r['url']} · {r.get('duration')} s{views}\n\n{r['text']}\n\n")
print(f"{len(records)}/{len(listing)} transcriptions, fichier greg_ecom_transcriptions.md")
