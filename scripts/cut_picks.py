#!/usr/bin/env python3
"""Cut every clip pick to its beat length into clips/, save stills into images/, log sources.csv, make a check sheet.
Clips shorter than the beat are cut at native length and marked with the slow-down speed the build applies."""
import bisect, csv, json, os, subprocess
from pathlib import Path
os.environ["PYTHONUTF8"] = "1"
ROOT = Path(__file__).resolve().parent.parent; os.chdir(ROOT)
P = json.loads(Path("transcript/picks.json").read_text()); shots = {s["n"]: s for s in json.loads(Path("transcript/shotlist.json").read_text())}
src = P["sources"]; rows = []; thumbs = []
def cuts(f):
    c = Path(f.replace("_hq.mp4", "_cuts.txt")); return [0.0] + ([float(x) for x in c.read_text().split()] if c.exists() else []) + [1e9]
for p in P["picks"]:
    s = shots[p["n"]]; need = s["end"] - s["start"]; S = src[p["src"]]; tag = f"{p['n']:03d}"
    if p["kind"] == "clip":
        c = cuts(S["file"]); nxt = c[bisect.bisect_right(c, p["in"] + 0.05)]
        avail = nxt - p["in"]; length = min(need, avail); speed = round(length / need, 3)
        out = f"clips/{tag}_{p['src']}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{p['in']:.3f}", "-i", S["file"], "-t", f"{length:.3f}", "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", "-y", out], check=True)
        p.update(file=out, src_len=round(length, 3), speed=speed)
        mid = length / 2; used = length
        thumbs.append((out, mid, tag))
    elif p["kind"] == "still":
        out = f"images/{tag}_{p['src']}_still.png"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{p['in']:.3f}", "-i", S["file"], "-frames:v", "1", "-y", out], check=True)
        p.update(file=out); used = 0; thumbs.append((out, 0, tag))
    elif p["kind"] == "photo":
        p.update(file=S["file"]); used = need; thumbs.append((S["file"], 0, tag))
    else:
        p.update(file=""); used = need
    rows.append([p.get("file", ""), p["what"], S["title"], S["site"], S["link"] + (f"&t={int(p['in'])}" if "youtube" in S["link"] and "in" in p else ""), round(used if p["kind"] != "still" else 0, 2)])
Path("transcript/picks.json").write_text(json.dumps(P, indent=1, ensure_ascii=False))
with open("sources.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["file", "what it shows", "source title", "channel or site", "link", "seconds used"]); w.writerows(rows)
# check sheet: one frame per pick
import tempfile; tmp = tempfile.mkdtemp(prefix="picks_chk_"); ins = []
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
for f, t, tag in thumbs:
    o = f"{tmp}/{tag}.png"
    subprocess.run(["ffmpeg", "-v", "error", *(["-ss", f"{t:.2f}"] if t else []), "-i", f, "-frames:v", "1", "-vf", f"scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,drawtext=fontfile={FONT}:text='{tag}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black", "-y", o], check=True)
    ins += ["-i", o]
n = len(ins) // 2; cols = 6; pad = (cols - n % cols) % cols
subprocess.run(["ffmpeg", "-v", "error", *ins, "-filter_complex", "".join(f"[{i}]" for i in range(n)) + f"xstack=inputs={n}:layout=" + "|".join(f"{(i%cols)*320}_{(i//cols)*180}" for i in range(n)) + ":fill=black", "-y", "output/picks_check.jpg"], check=True)
for p in P["picks"]:
    if p.get("speed", 1) < 0.999: print(f"shot {p['n']}: source {p['src_len']}s for {shots[p['n']]['end']-shots[p['n']]['start']:.2f}s -> speed {p['speed']}")
print("ok", len(rows), "rows logged")
