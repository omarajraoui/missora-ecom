"""Fetch TikTok's own French captions for every video. Videos without them are left to run.py (Whisper)."""
import glob, json, os, random, re, subprocess, sys, time
from datetime import datetime
from frnumbers import to_digits

BASE = os.path.dirname(os.path.abspath(__file__))
CHANNEL = "https://www.tiktok.com/@greg.ecom"
OUT, SUBS = os.path.join(BASE, "transcripts"), os.path.join(BASE, "subs")
YTDLP = os.path.join(BASE, ".venv/bin/yt-dlp")
os.makedirs(OUT, exist_ok=True); os.makedirs(SUBS, exist_ok=True)

def status(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(os.path.join(BASE, "status.txt"), "a") as f: f.write(line + "\n")

def vtt_segments(path):
    segments, start, end = [], None, None
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        timing = re.match(r"(\d+):(\d+):([\d.]+)\s+-->\s+(\d+):(\d+):([\d.]+)|(\d+):([\d.]+)\s+-->\s+(\d+):([\d.]+)", line)
        if timing:
            g = timing.groups()
            if g[0] is not None:
                start = int(g[0]) * 3600 + int(g[1]) * 60 + float(g[2]); end = int(g[3]) * 3600 + int(g[4]) * 60 + float(g[5])
            else:
                start = int(g[6]) * 60 + float(g[7]); end = int(g[8]) * 60 + float(g[9])
            continue
        if not line or line.startswith(("WEBVTT", "NOTE", "Kind:", "Language:")) or line.isdigit() or start is None:
            continue
        text = re.sub(r"<[^>]+>", "", line).strip()
        if text and (not segments or segments[-1]["text"] != text):
            segments.append({"start": round(start, 1), "end": round(end, 1), "text": to_digits(text)})
    return segments

ids = [line.split("|")[0] for line in open(os.path.join(BASE, "list.txt")) if line.strip()]
failures = without = 0
for n, vid in enumerate(ids, 1):
    target = os.path.join(OUT, f"{vid}.json")
    previous = json.load(open(target)) if os.path.exists(target) else None
    if previous and previous.get("source") == "tiktok":
        continue
    time.sleep(random.uniform(4, 8))
    r = subprocess.run([YTDLP, "-q", "--no-warnings", "--skip-download", "--write-subs", "--sub-langs", "fra-FR",
                        "--sub-format", "vtt", "--write-info-json", "-o", os.path.join(SUBS, "%(id)s.%(ext)s"),
                        f"{CHANNEL}/video/{vid}"], capture_output=True, text=True)
    info_path = os.path.join(SUBS, f"{vid}.info.json")
    if r.returncode != 0 or not os.path.exists(info_path):
        failures += 1
        status(f"SOUS-TITRES ECHEC {n}/{len(ids)} {vid}: {(r.stderr or 'rien reçu').strip()[-160:]}")
        if failures >= 3:
            status("ARRET sous-titres : 3 échecs de suite, probablement un blocage de TikTok. Rien n'a été contourné.")
            sys.exit(1)
        continue
    failures = 0
    meta = json.load(open(info_path))
    vtt = next(iter(glob.glob(os.path.join(SUBS, f"{vid}*.vtt"))), None)
    segments = vtt_segments(vtt) if vtt else []
    for path in [info_path] + glob.glob(os.path.join(SUBS, f"{vid}*.vtt")):
        os.remove(path)
    if not segments:
        without += 1
        status(f"SANS SOUS-TITRES {n}/{len(ids)} {vid} : Whisper s'en chargera")
        continue
    record = {"id": vid, "url": f"{CHANNEL}/video/{vid}", "source": "tiktok", "date": meta.get("upload_date"),
              "duration": meta.get("duration"), "description": meta.get("description") or meta.get("title"),
              "views": meta.get("view_count"), "likes": meta.get("like_count"), "comments": meta.get("comment_count"),
              "text": " ".join(s["text"] for s in segments), "segments": segments}
    if previous and previous.get("text"):
        record["whisper_text"] = previous["text"]
    tmp = target + ".tmp"; json.dump(record, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, target)
    status(f"SOUS-TITRES OK {n}/{len(ids)} {vid} ({record['date']})")
status(f"SOUS-TITRES TERMINE : {without} vidéo(s) sans sous-titres")
