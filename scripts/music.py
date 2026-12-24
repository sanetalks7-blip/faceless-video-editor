#!/usr/bin/env python3
"""Lay music under the finished video: reads music/cues.json, mixes below the voice, copies the picture untouched.
cues.json: level (LUFS of the music under the voice), tracks {key: {file, skip, tail}}, cues [[start, key], ...] (each runs to the next)."""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; C = json.loads((ROOT / "music/cues.json").read_text()); SR = 48000
def ff(*a, **k): return subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", *map(str, a)], check=True, cwd=ROOT, **k)
def lufs(f):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, cwd=ROOT).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+)", e)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+)", e)[-1])
def pcm_lufs(x):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"], input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode()
    return float(re.findall(r"I:\s+(-?[\d.]+)", p)[-1])
import lock_music; lock_music.check(C)  # the channel's tracks never change
T, pos = {}, {}
for k, t in C["tracks"].items():
    raw = ff("-i", t["file"], "-af", "acompressor=threshold=-30dB:ratio=2.5:attack=200:release=1500", "-ar", SR, "-ac", 2, "-f", "f32le", "-", capture_output=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2); T[k] = a[int(t.get("skip", 0) * SR): len(a) - int(t.get("tail", 8) * SR)]; pos[k] = 0
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=duration", "-select_streams", "a", "-of", "csv=p=0", "output/video_final.mp4"], cwd=ROOT, text=True))
bed = np.zeros((int(dur * SR), 2), np.float32); cues = C["cues"]; X = 4 * SR  # X = loop crossfade
def take(k, n):
    """n samples from where this track last stopped; crossfades over the loop point."""
    out = np.zeros((n, 2), np.float32); i = 0
    while i < n:
        a = T[k]; left = len(a) - pos[k]; m = min(left, n - i); s = a[pos[k]:pos[k] + m].copy()
        if i: f = min(X, m); s[:f] *= np.sqrt(np.linspace(0, 1, f))[:, None]
        if m == left and i + m < n: f = min(X, m); s[-f:] *= np.sqrt(np.linspace(1, 0, f))[:, None]
        out[i:i + m] += s; i += m; pos[k] += m
        if pos[k] >= len(a): pos[k] = 0; print(f"  {k} loops"); i = max(0, i - X) if i < n else i
    return out
for j, (st, k) in enumerate(cues):
    en = cues[j + 1][0] if j + 1 < len(cues) else dur
    a = max(0, int((st - 1.0) * SR)); b = min(len(bed), int((en + 2.0) * SR)); s = take(k, b - a)
    s *= 10 ** ((C["level"] - pcm_lufs(s)) / 20)
    fi, fo = int(2.5 * SR), int(3 * SR); s[:fi] *= np.linspace(0, 1, fi)[:, None]; s[-fo:] *= np.linspace(1, 0, fo)[:, None]
    bed[a:b] += s; print(f"{int(st // 60)}:{st % 60:04.1f} {k} {en - st:.0f}s")
for t in C.get("dips", []):  # music drops out just before a number card / key line and comes back after it
    a, b, c, d = (int(max(0, x) * SR) for x in (t - 1.6, t - 0.5, t + 1.4, t + 3.2))
    if b > a: bed[a:b] *= np.linspace(1, 0, b - a)[:, None]
    bed[b:c] = 0
    if d > c: bed[c:d] *= np.linspace(0, 1, min(d, len(bed)) - c)[:, None]
r = [20 * np.log10(np.sqrt((bed[i:i + SR] ** 2).mean()) + 1e-9) for i in range(0, len(bed) - SR, SR)]
print("quiet seconds:", [(i, round(v)) for i, v in enumerate(r) if v < -52 and 2 < i < len(r) - 3]); print("loud seconds:", [(i, round(v)) for i, v in enumerate(r) if v > -27])
bed.tofile(ROOT / "output/_bed.f32")
vi, _ = lufs("script/voiceover.mp3")
SFX = (ROOT / "output/sfx_bed.f32").exists()
if SFX:  # sound effects and clip sound from final.py ride with the music bed
    fxb = np.fromfile(ROOT / "output/sfx_bed.f32", np.float32).reshape(-1, 2)[: len(bed)]; bed[: len(fxb)] += fxb
bed.tofile(ROOT / "output/_bed.f32")
ff("-i", "output/video_final.mp4", "-i", "script/voiceover.mp3", "-f", "f32le", "-ar", SR, "-ac", 2, "-i", "output/_bed.f32", "-filter_complex",
   f"[1:a]aresample=192000,volume={-14 - vi + 0.3:.2f}dB,alimiter=limit=0.85:level=false:attack=2:release=60,aresample={SR},pan=stereo|c0=0.76*c0|c1=0.76*c0[v];[v][2:a]amix=inputs=2:duration=first:normalize=0,aresample=192000,alimiter=limit=0.85:level=false:attack=2:release=60,aresample={SR}[a]",
   "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "output/video_final_music.mp4")
(ROOT / "output/_bed.f32").unlink()
print("saved output/video_final_music.mp4", lufs("output/video_final_music.mp4"))
