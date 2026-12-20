#!/usr/bin/env python3
"""Check a finished video: check_final.py output/video_final.mp4
Length against the voice, loudness, black gaps, and shots that sit still (add clip_move / photo_move to those; text cards may hold still).
Stillness is measured on the full file at two moments 1.3 s apart, because a small preview makes slow moves look frozen."""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np
F = sys.argv[1]
def err(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", *a, "-f", "null", "-"], capture_output=True, text=True).stderr
def dur(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], text=True))
print(f"video {dur(F):.2f}s, voice {dur('script/voiceover.mp3'):.2f}s")
e = err("-i", F, "-vn", "-af", "ebur128=peak=true")
print("loudness", re.findall(r"I:\s+(-?[\d.]+)", e)[-1], "LUFS, peak", re.findall(r"Peak:\s+(-?[\d.]+)", e)[-1], "dBTP")
print("black:", re.findall(r"black_start:([\d.]+)", err("-i", F, "-an", "-vf", "scale=640:-2,blackdetect=d=0.3:pix_th=0.06")) or "none")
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
still = []
for tag, s in shots:
    if s["end"] - s["start"] < 1.8: continue
    m = (s["start"] + s["end"]) / 2; a, b = frame(m - 0.65), frame(m + 0.65); edge = abs(a - np.roll(a, 1, 1)).mean()
    if edge > 0.3 and abs(a - b).mean() / edge < 0.45: still.append(f"{tag} shot {s['n']} at {int(s['start'] // 60)}:{s['start'] % 60:04.1f}")
print("sitting still:", still or "none")
