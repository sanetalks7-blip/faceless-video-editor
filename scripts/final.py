#!/usr/bin/env python3
"""Join the main build (the opening) and every parts/<entry>/ into output/video_final.mp4 (one encode, full voice), and write credits.
  final.py [--check]     --check only tests timing and writes sources.csv + credits
Reads transcript/parts.json: {"main_end": seconds where the first part starts (0 = no main build), "main_label": "intro", "order": ["n09_name", ...]}.
main_end must sit just before the first part's first frame, never after it. The last part's "end" must equal the voice file's real length."""
import csv, json, subprocess, sys
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parent.parent)
for f, empty in (("shotlist", "[]"), ("build", "{}"), ("picks", '{"sources": {}, "picks": []}')):  # no main build: every shot is in a part
    if not Path(f"transcript/{f}.json").exists(): Path(f"transcript/{f}.json").write_text(empty)
sys.path.insert(0, str(Path(__file__).resolve().parent)); import build, fx
CFG = json.loads(Path("transcript/parts.json").read_text()); ORDER = CFG["order"]; CHECK = "--check" in sys.argv
J = lambda p: json.loads(Path(p).read_text())
segs, rows, pos = [], [], 0
def add(shots, picks, srcs, d, tag):
    global pos
    for s in shots:
        a = round(s["start"] * 30)
        if a != pos: sys.exit(f"{tag} shot {s['n']}: starts at frame {a}, expected {pos}")
        f = Path(d) / f"{s['n']:03d}.mp4"
        n = int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(f)], text=True).strip().strip(","))
        if n != s["frames"]: sys.exit(f"{f}: {n} frames, expected {s['frames']}")
        segs.append(f.resolve()); pos += n
        p = picks.get(s["n"])
        if p:
            S = srcs[p["src"]]; link = S["link"] + (f"&t={int(float(p['in']))}" if "youtube.com/watch" in S["link"] and not S.get("no_time") else "")
            rows.append([f"{int(s['start'] // 60)}:{s['start'] % 60:05.2f}", tag, p.get("what", ""), S["title"], S["site"], link, 0 if p["kind"] != "clip" else round(s["frames"] / 30, 2)])
cut = CFG.get("main_end", 0)
if cut:
    P = J("transcript/picks.json")
    add([s for s in J("transcript/shotlist.json") if s["start"] < cut], {p["n"]: p for p in P["picks"]}, P["sources"], "output/shots_build", CFG.get("main_label", "intro"))
for e in ORDER:
    T = Path("parts") / e / "transcript"; q = J(T / "picks.json")
    add(J(T / "shotlist.json"), {p["n"]: p for p in q["picks"]}, q["sources"], Path("parts") / e / "output/shots_build", e)
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "script/voiceover.mp3"], text=True))
print(f"{len(segs)} shots, {pos} frames = {pos / 30:.2f}s, voice {dur:.2f}s")
if abs(pos / 30 - dur) > 0.1: sys.exit("length mismatch")
Path("output/final_concat.txt").write_text("".join(f"file '{f}'\n" for f in segs))
with open("sources.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["time in video", "entry", "what it shows", "source title", "channel or site", "link", "seconds used"]); w.writerows(rows)
seen = {}
for r in rows: seen.setdefault((r[3], r[4]), r[5].split("&t=")[0])
Path("output/credits.txt").write_text("Footage and photo credits\n\n" + "\n".join(f"{t} - {c} - {l}" for (t, c), l in seen.items()) + "\n")
if CHECK: sys.exit("timing OK")
v = build.voice(None)
build.run("-f", "concat", "-safe", "0", "-i", "output/final_concat.txt", "-stream_loop", "-1", "-i", str(fx.dust_loop()), "-i", str(v),
    "-filter_complex", "[1:v]format=gbrp[d];[0:v]format=gbrp[m];[m][d]blend=all_mode=screen:all_opacity=0.55,noise=alls=7:allf=t,vignette=angle=PI/5.5,format=yuv420p[v]",
    "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "copy", "-frames:v", str(pos), "-movflags", "+faststart", "output/video_final.mp4")
build.run("-i", "output/video_final.mp4", "-vf", "scale=640:-2", "-c:v", "libx264", "-b:v", "105k", "-maxrate", "300k", "-bufsize", "900k", "-c:a", "aac", "-ac", "1", "-b:a", "40k", "-movflags", "+faststart", "output/video_final_preview.mp4")
print("saved output/video_final.mp4")
