#!/usr/bin/env python3
"""Contact sheet of candidate windows: each row = one window, 8 evenly spaced frames, labelled.
usage: strips.py out.jpg file:start:end[:label] ..."""
import os, subprocess, sys, tempfile
os.environ["PYTHONUTF8"] = "1"
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
out, specs = sys.argv[1], sys.argv[2:]
rows, tmp = [], tempfile.mkdtemp()
for k, sp in enumerate(specs):
    f, a, b, *lab = sp.split(":")
    a, b = float(a), float(b); lab = lab[0] if lab else f"{os.path.basename(f)[:6]} {a:.0f}-{b:.0f}"
    frames = []
    for i in range(8):
        t = a + (b - a) * i / 7
        p = f"{tmp}/{k}_{i}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", f, "-frames:v", "1", "-vf",
                        f"scale=240:135,drawtext=fontfile={FONT}:text='{lab} @{t:.1f}':x=3:y=3:fontsize=13:fontcolor=yellow:box=1:boxcolor=black@0.7", "-y", p], check=True)
        frames.append(p)
    r = f"{tmp}/row{k}.png"
    subprocess.run(["ffmpeg", "-v", "error", *sum([["-i", x] for x in frames], []), "-filter_complex", f"hstack=8", "-y", r], check=True)
    rows.append(r)
subprocess.run(["ffmpeg", "-v", "error", *sum([["-i", x] for x in rows], []), "-filter_complex", f"vstack={len(rows)}" if len(rows) > 1 else "null", "-y", out], check=True)
print(out)
