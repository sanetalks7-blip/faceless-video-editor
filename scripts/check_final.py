#!/usr/bin/env python3
"""Check a finished video: check_final.py output/video_final.mp4
Length against the voice, loudness, black gaps, and shots that sit still (add clip_move / photo_move to those; text cards may hold still).
Stillness is measured on the full file at two moments 1.3 s apart, because a small preview makes slow moves look frozen."""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
F = sys.argv[1]
def err(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", *a, "-f", "null", "-"], capture_output=True, text=True).stderr
def dur(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], text=True))
print(f"video {dur(F):.2f}s, voice {dur('script/voiceover.mp3'):.2f}s")
POOL = ThreadPoolExecutor(6)  # the checks don't depend on each other: run them side by side
loud = POOL.submit(err, "-i", F, "-vn", "-af", "ebur128=peak=true")
def black(t0, n):  # one stretch of the video, 1 s longer than its share so a gap on the border is not missed
    return [round(t0 + float(x), 1) for x in re.findall(r"black_start:([\d.]+)", err("-ss", f"{t0:.3f}", "-t", f"{n + 1:.3f}", "-i", F, "-an", "-vf", "scale=640:-2,blackdetect=d=0.3:pix_th=0.06"))]
D = dur(F); blacks = [POOL.submit(black, D * k / 5, D / 5) for k in range(5)]
def frame(t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{t:.3f}", "-i", F, "-frames:v", "1", "-vf", "scale=960:540,gblur=sigma=2,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(r, np.uint8).astype(float).reshape(540, 960)
shots = []
C = json.loads(Path("transcript/parts.json").read_text()) if Path("transcript/parts.json").exists() else {"main_end": 1e9, "order": []}
for tag, d in [("main", Path("."))] + [(e, Path("parts") / e) for e in C["order"]]:
    f = d / "transcript/shotlist.json"
    if not f.exists(): continue
    picks = {p["n"] for p in json.loads((d / "transcript/picks.json").read_text())["picks"]}
    shots += [(tag, s) for s in json.loads(f.read_text()) if s["n"] in picks and not (tag == "main" and s["start"] >= C.get("main_end", 1e9))]
def sits(x):
    tag, s = x
    if s["end"] - s["start"] < 1.8: return None
    m = (s["start"] + s["end"]) / 2; a, b = frame(m - 0.65), frame(m + 0.65); edge = abs(a - np.roll(a, 1, 1)).mean()
    if edge > 0.3 and abs(a - b).mean() / edge < 0.45: return f"{tag} shot {s['n']} at {int(s['start'] // 60)}:{s['start'] % 60:04.1f}"
still = [x for x in POOL.map(sits, shots) if x]
e = loud.result()
print("loudness", re.findall(r"I:\s+(-?[\d.]+)", e)[-1], "LUFS, peak", re.findall(r"Peak:\s+(-?[\d.]+)", e)[-1], "dBTP")
print("black:", sorted({x for b in blacks for x in b.result()}) or "none")
print("sitting still:", still or "none")

# picture drift: with constant 30 fps the last frame sits at (frames-1)/30; a gap means the picture runs late against the voice
_f = sys.argv[1] if len(sys.argv) > 1 else "output/video_final.mp4"
_t = sorted(float(x.strip(",")) for x in subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time", "-of", "csv=p=0", _f], text=True).split() if x.strip(",") not in ("", "N/A"))
print(f"picture drift: {_t[-1] - _t[0] - (len(_t) - 1) / 30:+.3f}s", "" if abs(_t[-1] - _t[0] - (len(_t) - 1) / 30) < 0.02 else "<- FIX: picture runs late")
