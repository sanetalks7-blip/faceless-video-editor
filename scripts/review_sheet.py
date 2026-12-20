#!/usr/bin/env python3
"""Review sheets: one frame per shot with its line and must-show, 12 shots a sheet, for an independent reviewer.
usage: review_sheet.py [--from N] [--to N] [--video output/video.mp4]
  default frames come from the cut picks (clips/, images/); --video samples the rendered video instead (cards included).
Writes output/review/sheet_NN.jpg and output/review/review_todo.json (n, line, must, pick, kind)."""
import argparse, json, os, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

os.environ["PATH"] = f"{Path.home()}/.local/bin:" + os.environ["PATH"]
ROOT = Path(__import__("os").environ.get("VIDEO_ROOT") or Path(__file__).resolve().parent.parent)  # parts/<entry>/ when run by part.py
os.chdir(ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--from", dest="a", type=int, default=1); ap.add_argument("--to", dest="b", type=int, default=10**6); ap.add_argument("--video")
A = ap.parse_args()
shots = json.loads(Path("transcript/shotlist.json").read_text())
beats = json.loads(Path("transcript/beats.json").read_text())
picks = {p["n"]: p for p in json.loads(Path("transcript/picks.json").read_text())["picks"]}
cfg = json.loads(Path("transcript/build.json").read_text()) if Path("transcript/build.json").exists() else {}
cardof = {int(k): t for t in ("headline", "paper", "photo_card") for k in cfg.get(t, {})}
out = Path("output/review"); out.mkdir(parents=True, exist_ok=True); tmp = out / "frames"; tmp.mkdir(exist_ok=True)
F = "/System/Library/Fonts/Supplemental/Arial.ttf"; f1, f2 = ImageFont.truetype(F, 22), ImageFont.truetype(F, 17)
CW, CH, TH = 480, 270, 150
todo, cells = [], []
for s in shots:
    n = s["n"]
    if not (A.a <= n <= A.b) or s.get("type") == "todo": continue
    b = beats[n - 1] if n - 1 < len(beats) else {}
    must = b.get("must", {}); p = picks.get(n, {})
    fr = tmp / f"{n:03d}.png"; src = None; t = 0
    if A.video:
        src, t = A.video, s["start"] - float(os.environ.get("PART_OFFSET", 0)) + min(1.2, (s["end"] - s["start"]) * 0.6)
    elif p.get("file"):
        src = p["file"]; t = 0 if p.get("kind") != "clip" else min(0.8, p.get("src_len", 1) / 2)
    if src:
        subprocess.run(["ffmpeg", "-v", "error", *(["-ss", f"{t:.2f}"] if t else []), "-i", src, "-frames:v", "1", "-vf", f"scale={CW}:{CH}:force_original_aspect_ratio=decrease,pad={CW}:{CH}:(ow-iw)/2:(oh-ih)/2", "-y", str(fr)], check=True)
        img = Image.open(fr).convert("RGB")
    else:
        img = Image.new("RGB", (CW, CH), (40, 30, 30)); ImageDraw.Draw(img).text((20, 120), f"CARD: {cardof.get(n, b.get('card', '?'))}", font=f1, fill="white")
    cell = Image.new("RGB", (CW, CH + TH), (15, 15, 15)); cell.paste(img, (0, 0)); d = ImageDraw.Draw(cell)
    d.rectangle((0, 0, 60, 30), fill="black"); d.text((6, 3), str(n), font=f1, fill="yellow")
    y = CH + 4
    for ln in textwrap.wrap("“" + s.get("line", "") + "”", 52)[:3]: d.text((6, y), ln, font=f2, fill="white"); y += 20
    m = f"MUST: {must.get('subject', '?')} / {must.get('action', '?')}"
    for ln in textwrap.wrap(m, 52)[:2]: d.text((6, y), ln, font=f2, fill=(255, 200, 80)); y += 20
    d.text((6, y), textwrap.shorten("PICK: " + (p.get("what") or b.get("show", "")), 56), font=f2, fill=(150, 200, 255))
    cells.append(cell)
    todo.append({"n": n, "line": s.get("line", ""), "must": must, "pick": p.get("what") or b.get("show", ""), "kind": p.get("kind") or cardof.get(n, "card"), "sheet": None})
for k in range(0, len(cells), 12):
    grp = cells[k:k + 12]; sheet = Image.new("RGB", (CW * 3, (CH + TH) * ((len(grp) + 2) // 3)), (0, 0, 0))
    for i, c in enumerate(grp): sheet.paste(c, ((i % 3) * CW, (i // 3) * (CH + TH)))
    name = out / f"sheet_{k // 12 + 1:02d}.jpg"; sheet.save(name, quality=88)
    for t in todo[k:k + 12]: t["sheet"] = str(name)
(out / "review_todo.json").write_text(json.dumps(todo, indent=1, ensure_ascii=False))
print(f"{len(todo)} shots on {(len(cells) + 11) // 12} sheets in {out}")
