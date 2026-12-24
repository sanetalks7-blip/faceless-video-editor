#!/usr/bin/env python3
"""The channel's locked music (user, 2026-12-23: the same six tracks in every Penalty Box Files video).
  python3 scripts/lock_music.py          copy the tracks into music/options/ and write music/cues.json from the parts
  python3 scripts/lock_music.py --check  check that music/cues.json uses only the locked tracks (music.py runs this too)
An existing cues.json is kept; pass --force to write it again. Another channel: set "unlocked": "<why>" in cues.json."""
import hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
SRC = [ROOT / "assets/music", Path.home() / ".claude/skills/faceless-video-editor/assets/music"]
# key: (file, md5, skip, tail)
TRACKS = {
    "long_note": ("Long Note Four - Kevin MacLeod.mp3", "6bdeb69d1962a396c3b990c8a1e83592", 20, 10),
    "docks_sax": ("Night on the Docks - Sax - Kevin MacLeod.mp3", "c3292202a2cbdd06108d00d63b4a6444", 8, 6),
    "docks_piano": ("Night on the Docks - Kevin MacLeod.mp3", "d3483289d505fd3780639fe2f118a5ab", 8, 6),
    "at_rest": ("At Rest - Kevin MacLeod.mp3", "bf44dbacfe215913b9977a21a22c30c4", 0, 8),
    "wounded": ("Wounded - Kevin MacLeod.mp3", "b6fb0154fd7d41f854a04c50fbc05fc0", 0, 8),
    "cryptic": ("Cryptic Sorrow - Kevin MacLeod.mp3", "d51d3318867eda2aa7e1cb1f60069a58", 0, 8),
}
# order used in videos 3 and 4: intro and last entry long_note, outro at_rest, entries between cycle through this
ENTRIES = ["docks_sax", "docks_piano", "wounded", "docks_sax", "cryptic", "docks_piano", "wounded", "docks_sax", "docks_piano"]
md5 = lambda f: hashlib.md5(Path(f).read_bytes()).hexdigest()

def check(cues):
    """Stop unless every track in use is one of the locked files."""
    if cues.get("unlocked"): print("music lock off:", cues["unlocked"]); return
    ok = {t[1] for t in TRACKS.values()}
    bad = [t["file"] for t in cues["tracks"].values() if not (ROOT / t["file"]).exists() or md5(ROOT / t["file"]) not in ok]
    if bad: sys.exit(f"MUSIC IS LOCKED: not one of the channel's tracks, or missing: {bad}\nRun scripts/lock_music.py. See references/music.md.")
    print("music lock: ok")

def main():
    out = ROOT / "music/cues.json"
    if "--check" in sys.argv: return check(json.loads(out.read_text()))
    src = next((d for d in SRC if d.exists()), None) or sys.exit("assets/music not found in the skill")
    (ROOT / "music/options").mkdir(parents=True, exist_ok=True)
    for f, h, *_ in TRACKS.values():
        d = ROOT / "music/options" / f
        if not d.exists() or md5(d) != h: shutil.copy2(src / f, d)
        if md5(d) != h: sys.exit(f"wrong file in the skill: {f}")
    print("six locked tracks are in music/options/")
    if out.exists() and "--force" not in sys.argv: check(json.loads(out.read_text())); return print("kept the existing music/cues.json")
    P = ROOT / "transcript/parts.json"
    if not P.exists(): return print("no transcript/parts.json yet: run again when the parts are planned")
    order = json.loads(P.read_text())["order"]
    st = [json.loads((ROOT / f"transcript/proposals/{n}.json").read_text())["start"] for n in order]
    if len(order) < 3: sys.exit("needs an intro, entries and an outro: write music/cues.json by hand")
    mid = len(order) - 3; keys = ["long_note"] + [ENTRIES[i % len(ENTRIES)] for i in range(mid)] + ["long_note", "at_rest"]
    st[0] = 0
    out.write_text(json.dumps({"level": -33, "tracks": {k: {"file": f"music/options/{f}", "skip": s, "tail": t} for k, (f, _, s, t) in TRACKS.items()},
                               "cues": [[a, k] for a, k in zip(st, keys)], "dips": st[1:-1]}, indent=1))
    check(json.loads(out.read_text())); print("wrote music/cues.json:", ", ".join(f"{a:g} {k}" for a, k in zip(st, keys)))
if __name__ == "__main__": main()
