"""Download and transcribe every video of @greg.ecom, resumable. Personal use only."""
import json, os, random, subprocess, sys, time
from datetime import datetime
import numpy as np
from faster_whisper import WhisperModel

BASE = os.path.dirname(os.path.abspath(__file__))
CHANNEL = "https://www.tiktok.com/@greg.ecom"
OUT, AUDIO = os.path.join(BASE, "transcripts"), os.path.join(BASE, "audio")
STATUS = os.path.join(BASE, "status.txt")
YTDLP = os.path.join(BASE, ".venv/bin/yt-dlp")
os.makedirs(OUT, exist_ok=True); os.makedirs(AUDIO, exist_ok=True)

def status(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(STATUS, "a") as f: f.write(line + "\n")

def decode(path):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32)

ids = [line.split("|")[0] for line in open(os.path.join(BASE, "list.txt")) if line.strip()]
model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)
failures = 0
for n, vid in enumerate(ids, 1):
    target = os.path.join(OUT, f"{vid}.json")
    if os.path.exists(target):
        continue
    url = f"{CHANNEL}/video/{vid}"
    audio = os.path.join(AUDIO, f"{vid}.m4a")
    info_path = os.path.join(AUDIO, f"{vid}.info.json")
    if not os.path.exists(audio):
        time.sleep(random.uniform(5, 10))
        r = subprocess.run([YTDLP, "-q", "--no-warnings", "-f", "bestaudio/best", "-x", "--audio-format", "m4a",
                            "--write-info-json", "-o", os.path.join(AUDIO, "%(id)s.%(ext)s"), url], capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(audio):
            failures += 1
            status(f"ECHEC {n}/{len(ids)} {vid}: {(r.stderr or 'audio absent').strip()[-200:]}")
            if failures >= 3:
                status("ARRET : 3 échecs de suite, probablement un blocage de TikTok. Rien n'a été contourné.")
                sys.exit(1)
            continue
    failures = 0
    meta = json.load(open(info_path)) if os.path.exists(info_path) else {}
    t = time.time()
    segments, _ = model.transcribe(decode(audio), language="fr", vad_filter=True, beam_size=1)
    segments = [{"start": round(s.start, 1), "end": round(s.end, 1), "text": s.text.strip()} for s in segments]
    record = {"id": vid, "url": url, "date": meta.get("upload_date"), "duration": meta.get("duration"),
              "description": meta.get("description") or meta.get("title"), "views": meta.get("view_count"),
              "likes": meta.get("like_count"), "comments": meta.get("comment_count"),
              "text": " ".join(s["text"] for s in segments), "segments": segments}
    tmp = target + ".tmp"
    json.dump(record, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, target)
    for path in (audio, info_path):
        if os.path.exists(path): os.remove(path)
    status(f"OK {n}/{len(ids)} {vid} ({record['date']}) en {time.time()-t:.0f}s")

# One readable file with everything, oldest first.
records = sorted((json.load(open(os.path.join(OUT, f))) for f in os.listdir(OUT) if f.endswith(".json")), key=lambda r: r.get("date") or "")
with open(os.path.join(BASE, "greg_ecom_transcriptions.md"), "w") as f:
    f.write(f"# Transcriptions @greg.ecom ({len(records)} vidéos)\n\nTranscription automatique (Whisper small) : les chiffres et les noms peuvent contenir des erreurs. Usage personnel.\n\n")
    for r in records:
        d = r.get("date") or ""
        f.write(f"## {d[:4]}-{d[4:6]}-{d[6:]} · {(r.get('description') or '').splitlines()[0][:90] if r.get('description') else ''}\n\n{r['url']} · {r.get('duration')} s · {r.get('views')} vues\n\n{r['text']}\n\n")
status(f"TERMINE : {len(records)} transcriptions, fichier greg_ecom_transcriptions.md")
