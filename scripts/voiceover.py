#!/usr/bin/env python3
"""Voiceover through GenAI Pro (Lumenon API, an ElevenLabs reseller). Key: GENAIPRO_API_KEY in ./.env.
Run from the project folder:
  python3 scripts/voiceover.py credits
  python3 scripts/voiceover.py voices "narrator"
  python3 scripts/voiceover.py quote
  python3 scripts/voiceover.py clones                      (your cloned voices, Lumenon "Max" engine)
  python3 scripts/voiceover.py make --voice-id ID [--model multilingual_v2] [--speed 1.0] --yes      (ElevenLabs voice)
  python3 scripts/voiceover.py make --clone-id ID [--max-model max-hd] [--speed 1.0] --yes          (cloned voice)
'make' spends credits (ElevenLabs about 1 per character, Max about 0.7) and needs --yes, given only after the user agreed.
Both engines draw on the same credit balance. Max returns phrase subtitles only: word timings come from faster-whisper.
Long scripts are split on paragraph ends, generated part by part, joined with ffmpeg into script/voiceover.mp3.
If the API returns word/character timings they are shifted by each part's start and saved to transcript/words.json."""
import argparse, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

os.environ["PYTHONUTF8"] = "1"
ROOT = Path(__file__).resolve().parent.parent
API, UA = "https://lumenon.ai/api", "tts-client/1.0"
PART_LIMIT = 4500  # characters per request


def key():
    for l in (ROOT / ".env").read_text().splitlines():
        if l.startswith("GENAIPRO_API_KEY=") and l.split("=", 1)[1].strip():
            return l.split("=", 1)[1].strip()
    sys.exit("GENAIPRO_API_KEY missing in .env")


def call(path, body=None):
    k = key()
    r = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                               headers={"Authorization": "Bearer " + k, "User-Agent": UA, "Content-Type": "application/json"})
    try:
        for wait in (10, 20, 40, 60, 60, 0):  # reads survive a short outage; paid requests (body) are never re-sent
            try:
                return json.load(urllib.request.urlopen(r, timeout=60))
            except urllib.error.HTTPError as e:
                if body or e.code < 500 or not wait: raise
            except (urllib.error.URLError, TimeoutError) as e:
                if body or not wait: sys.exit(f"{path}: no connection ({e})")
            time.sleep(wait)
    except urllib.error.HTTPError as e:
        sys.exit(f"{path}: HTTP {e.code} {e.read(300).decode(errors='replace').replace(k, '***')}")


def left():
    now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    return sum(c["amount"] for c in call("/v1/labs/credits") if c["expire_at"] > now)


SCRIPT = "script.txt"  # --file picks another text in script/, e.g. intro.txt -> script/intro.mp3


def script_text():
    return (ROOT / "script" / SCRIPT).read_text(encoding="utf-8").strip()


def parts(t):
    out, cur = [], ""
    for para in [p.strip() for p in t.split("\n\n") if p.strip()]:
        if cur and len(cur) + 2 + len(para) > PART_LIMIT:
            out.append(cur); cur = para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    return out + ([cur] if cur else [])


def duration(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def max_rate(n):
    return -(-n * 7 // 10)  # Max: 7 credits per 10 characters, rounded up (matched a real task: 116 chars -> 82)


def gen_part(i, text, a, work):
    out, state, key = work / f"part{i:02d}.mp3", work / f"part{i:02d}.task", work / f"part{i:02d}.key"
    sig = json.dumps([a.clone_id or a.voice_id, a.max_model if a.clone_id else a.model, a.speed, text])
    if (out.exists() or state.exists()) and (not key.exists() or key.read_text() != sig):
        sys.exit(f"{work.name}/ holds part {i} from a different voice or text. Move that folder aside first (nothing was spent).")
    if out.exists():
        return out, json.loads((work / f"part{i:02d}.json").read_text())
    key.write_text(sig)
    if state.exists():  # resume instead of paying twice
        tid = state.read_text()
    elif a.clone_id:
        tid = call("/v1/tts/max", {"content": text, "voice_asset_id": a.clone_id, "tts_model": a.max_model, "language": "en",
                                   "speed": a.speed, "volume": 1, "pitch": 0})["id"]
        state.write_text(tid)
    else:
        tid = call("/v1/labs/task", {"input": text, "voice_id": a.voice_id, "model_id": a.model, "stability": a.stability,
                                     "similarity": a.similarity, "style": a.style, "speed": a.speed,
                                     "use_speaker_boost": True, "with_timestamps": True})["task_id"]
        state.write_text(tid)
    for _ in range(240):
        r = call(f"/v1/tts/max/{tid}" if a.clone_id else f"/v1/labs/task/{tid}")
        if r.get("status") == "completed" and r.get("result"):
            break
        if r.get("status") in ("failed", "error") or r.get("error"):
            state.unlink(); sys.exit(f"Part {i}: voice task failed: {r.get('error') or r.get('status')}")
        time.sleep(5)
    else:
        sys.exit("Still processing. Run the same command again: it resumes without paying twice.")
    out.write_bytes(urllib.request.urlopen(urllib.request.Request(r["result"], headers={"User-Agent": UA}), timeout=180).read())
    (work / f"part{i:02d}.json").write_text(json.dumps(r))
    state.unlink()
    return out, r


def timings(r):
    """Return [(word, start, end)] if the response carries ElevenLabs-style alignment, else None."""
    al = r.get("alignment") or r.get("normalized_alignment") or (r.get("result_data") or {}).get("alignment")
    if not al or "characters" not in al:
        return None
    words, cur, s, e = [], "", None, None
    for ch, cs, ce in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur: words.append((cur, s, e)); cur = ""
        else:
            if not cur: s = cs
            cur += ch; e = ce
    if cur: words.append((cur, s, e))
    return words


def make(a):
    stem = "voiceover" if SCRIPT == "script.txt" else Path(SCRIPT).stem
    out = ROOT / "script" / f"{stem}.mp3"
    if out.exists():
        sys.exit(f"{out.relative_to(ROOT)} already exists: rename it first (nothing was spent)")
    t = script_text(); before = left(); need = max_rate(len(t)) if a.clone_id else len(t)
    if need > before:
        sys.exit(f"Not enough credits: need about {need}, have {before:.0f}")
    if not a.yes:
        sys.exit(f"{len(t)} characters, about {need} of {before:.0f} credits. Re-run with --yes after the user agrees.")
    work = ROOT / "script" / ("parts" if stem == "voiceover" else f"parts_{stem}"); work.mkdir(exist_ok=True)
    files, words, offset, have_times = [], [], 0.0, True
    # every part is sent at once: the service can hold a single part for many minutes
    from concurrent.futures import ThreadPoolExecutor
    def safe(ip):
        try: return gen_part(*ip, a, work)
        except SystemExit as e: return e
    with ThreadPoolExecutor(8) as ex:
        done = list(ex.map(safe, enumerate(parts(t), 1)))
    bad = [str(d) for d in done if isinstance(d, SystemExit)]
    if bad:
        sys.exit("\n".join(bad))
    for f, r in done:
        files.append(f)
        w = timings(r)
        if w is None: have_times = False
        else: words += [{"word": x, "start": round(s + offset, 3), "end": round(e + offset, 3)} for x, s, e in w]
        offset += duration(f)
    if len(files) == 1:
        out.write_bytes(files[0].read_bytes())
    else:
        lst = work / "list.txt"; lst.write_text("".join(f"file '{f.name}'\n" for f in files))
        subprocess.run(["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "libmp3lame", "-b:a", "192k", "-y", str(out)], check=True)
    if have_times and words and stem == "voiceover":
        (ROOT / "transcript" / "words.json").write_text(json.dumps(words, indent=1))
        print("word timings from the voice engine saved to transcript/words.json")
    else:
        print("no word timings returned: transcribe with faster-whisper (step 4)")
    after = left()
    print(f"saved {out}  {duration(out):.1f}s  cost {before - after:.0f} credits, {after:.0f} left")


def main():
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="c", required=True)
    s.add_parser("credits"); v = s.add_parser("voices"); v.add_argument("search", nargs="?", default="")
    s.add_parser("quote")
    s.add_parser("clones")
    m = s.add_parser("make"); g = m.add_mutually_exclusive_group(required=True)
    g.add_argument("--voice-id"); g.add_argument("--clone-id")
    m.add_argument("--max-model", default="max-hd", choices=["max-hd", "max-turbo"])
    m.add_argument("--model", default="multilingual_v2")
    for n, dflt in (("speed", 1.0), ("stability", .75), ("similarity", .5), ("style", 0.0)):
        m.add_argument("--" + n, type=float, default=dflt)
    m.add_argument("--yes", action="store_true")
    for sp in (m, s.choices["quote"]): sp.add_argument("--file", default="script.txt", help="text file in script/")
    a = p.parse_args()
    global SCRIPT; SCRIPT = getattr(a, "file", "script.txt")
    if a.c == "credits": print(f"{left():.0f} credits")
    elif a.c == "quote":
        t = script_text(); print(f"{len(t)} characters in {len(parts(t))} part(s): about {len(t)} credits with an ElevenLabs voice, "
                                 f"{max_rate(len(t))} with a cloned voice; {left():.0f} available")
    elif a.c == "clones":
        for x in call("/v1/tts/voice-assets?page=1&limit=50").get("items", []):
            print(x["id"], "|", x["title"], "|", x["status"], f'{x["duration_ms"] / 1000:.0f}s sample')
    elif a.c == "voices":
        r = call("/v1/labs/voices?include_custom_rates=false&page_size=20&search=" + urllib.parse.quote(a.search))
        for x in r if isinstance(r, list) else r.get("voices", []):
            print(x["voice_id"], "|", x["name"], "|", x.get("gender"), x.get("accent"), x.get("locale"))
    else: make(a)


if __name__ == "__main__":
    main()
