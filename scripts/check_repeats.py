#!/usr/bin/env python3
"""No-repeat rule: flag any image used twice in a range of shots.
  check_repeats.py --from N --to N [--gap 0]
Compares each shot's source picture (the still file, or a clip's middle frame) with a 16x16 average hash,
so the same photo is caught even when two shots crop it differently. Interview/game clips count as the
same image only if their frames match. Exit code 1 when repeats are found."""
import argparse, json, subprocess, sys
from pathlib import Path
from PIL import Image
import numpy as np
ROOT = Path(__import__("os").environ.get("VIDEO_ROOT") or Path(__file__).resolve().parent.parent)  # parts/<entry>/ when run by part.py
def ahash(img):
    a = np.asarray(img.convert("L"))
    ys, xs = np.where(a > 18)
    if len(xs): img = img.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    g = np.asarray(img.convert("L").resize((16, 16), Image.LANCZOS), float)
    return g > g.mean()
def frame(p):
    f = ROOT / p["file"]
    if p["kind"] == "still": return Image.open(f)
    out = ROOT / "output/_rep.png"
    d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], text=True))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(d / 2), "-i", str(f), "-frames:v", "1", str(out)], check=True)
    return Image.open(out)
ap = argparse.ArgumentParser(); ap.add_argument("--from", dest="a", type=int, required=True); ap.add_argument("--to", dest="b", type=int, required=True)
a = ap.parse_args()
P = [p for p in json.load(open(ROOT / "transcript/picks.json"))["picks"] if a.a <= p["n"] <= a.b and p.get("file")]
H = [(p, ahash(frame(p))) for p in P]
def other_moment(p, q):  # two different moments of one interview or game film are fine
    return p["kind"] == q["kind"] == "clip" and p["src"] == q["src"] and abs(float(p["in"]) - float(q["in"])) > 4
bad = [(p["n"], q["n"]) for i, (p, h) in enumerate(H) for q, k in H[i + 1:] if (h != k).sum() <= 26 and not other_moment(p, q)]
for x, y in bad: print(f"REPEAT: shot {x} and shot {y} show the same image")
print("no repeats" if not bad else f"{len(bad)} repeat(s)"); sys.exit(1 if bad else 0)
