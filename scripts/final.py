#!/usr/bin/env python3
"""Join the main build (the opening) and every parts/<entry>/ into output/video_final.mp4 (one encode, full voice), and write credits.
  final.py [--check]     --check only tests timing and writes sources.csv + credits
  final.py --splice ENTRY[,ENTRY]   fast fix: re-encode only those parts and stream-copy the rest of the last full render
                                    (the full render puts a keyframe at every part start). Minutes become seconds.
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
SPLICE = sys.argv[sys.argv.index("--splice") + 1].split(",") if "--splice" in sys.argv else []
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
# sound layer: each part's output/fxbed.f32 (written by part.py) placed at the part's first frame
import numpy as np
SR = 48000; bed = np.zeros((int(pos / 30 * SR), 2), np.float32)
for e in ORDER:
    f = Path("parts") / e / "output/fxbed.f32"
    if f.exists():
        a = np.fromfile(f, np.float32).reshape(-1, 2); i = int(round(J(Path("parts") / e / "transcript/shotlist.json")[0]["start"] * SR)); a = a[: len(bed) - i]; bed[i:i + len(a)] += a
np.clip(bed, -0.95, 0.95).tofile("output/sfx_bed.f32")
starts = [round(J(Path("parts") / e / "transcript/shotlist.json")[0]["start"] * 30) for e in ORDER]
TEX = "blend=all_mode=screen:all_opacity=0.55,noise=alls=7:allf=t,vignette=angle=PI/5.5,format=yuv420p"
AUD = "[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0[vo];[vo][3:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89:level=false[a]"
keys = json.loads(Path("output/final_keys.json").read_text()) if Path("output/final_keys.json").exists() else None
if SPLICE:
    sys.exit("--splice is not reliable yet (2026-12-22: frames shifted after a raw H.264 join). Use the full render.")
    if keys != starts or not Path("output/video_final.mp4").exists(): sys.exit("no full render with part keyframes yet: run final.py once without --splice")
    import shutil
    bounds = starts + [pos]; pieces = []; tmp = Path("output/splice"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    # group consecutive parts into runs: copied runs come from the old file, changed parts are re-encoded
    for k, e in enumerate(ORDER):
        a, b = bounds[k], bounds[k + 1]; out = tmp / f"{k:02d}.h264"
        if e in SPLICE:
            lst = tmp / f"{k:02d}.txt"; d = Path("parts") / e / "output/shots_build"
            lst.write_text("".join(f"file '{(d / f'{s_["n"]:03d}.mp4').resolve()}'\n" for s_ in J(Path("parts") / e / "transcript/shotlist.json")))
            build.run("-f", "concat", "-safe", "0", "-i", str(lst), "-stream_loop", "-1", "-i", str(fx.dust_loop()),
                "-filter_complex", f"[1:v]format=gbrp[d];[0:v]format=gbrp[m];[m][d]{TEX}[v]", "-map", "[v]", "-an",
                "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-frames:v", str(b - a), "-bsf:v", "h264_mp4toannexb", "-f", "h264", str(out))
        else:  # closed GOPs with an IDR at every part start: copy the part's packets as raw H.264
            build.run("-ss", f"{a / 30:.6f}", "-i", "output/video_final.mp4", "-frames:v", str(b - a), "-map", "0:v", "-c", "copy", "-bsf:v", "h264_mp4toannexb", "-f", "h264", str(out))
        pieces.append(out)
    with open(tmp / "all.h264", "wb") as w:  # byte-join; timestamps are rebuilt from the frame rate when muxing
        for x in pieces: w.write(x.read_bytes())
    build.run("-fflags", "+genpts", "-r", "30", "-f", "h264", "-i", str(tmp / "all.h264"), "-i", str(v), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "output/sfx_bed.f32",
        "-filter_complex", AUD.replace("[2:a]", "[1:a]").replace("[3:a]", "[2:a]"), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart", "output/video_final_new.mp4")
    n = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", "output/video_final_new.mp4"], text=True).strip())
    vd = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", "output/video_final_new.mp4"], text=True))
    if n != pos or abs(vd - pos / 30) > 0.1: sys.exit(f"splice gave {n} frames / {vd:.2f}s, expected {pos} / {pos / 30:.2f}s: old file kept, run the full render")
    Path("output/video_final_new.mp4").replace("output/video_final.mp4"); shutil.rmtree(tmp)
    sys.exit("saved output/video_final.mp4 (spliced; preview not rebuilt)")
# each part is encoded on its own (three at a time) and kept: after a fix only the changed part is encoded again.
# -r 30: rebuild timestamps; without it small gaps between segments push the picture late (0.4 s by the end)
import hashlib
from concurrent.futures import ThreadPoolExecutor
CH = Path("output/final_chunks"); CH.mkdir(exist_ok=True)
groups = [(e, [f for f in segs if f"/parts/{e}/" in str(Path(f).resolve())]) for e in ORDER]
if cut: groups.insert(0, ("main", [f for f in segs if "/parts/" not in str(Path(f).resolve())]))
if [str(f) for _, g in groups for f in g] != [str(f) for f in segs]: sys.exit("parts and segment list disagree")
def packets(f): return int(subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(f)], text=True).strip().strip(","))
def chunk(x):
    e, g = x; o = CH / f"{e}.mp4"; sf = CH / f"{e}.sig"
    sig = hashlib.md5(json.dumps([TEX, [[str(f), Path(f).stat().st_size, Path(f).stat().st_mtime] for f in g]]).encode()).hexdigest()
    if o.exists() and sf.exists() and sf.read_text() == sig: return o, packets(o)
    n = sum(packets(f) for f in g); lst = CH / f"{e}.txt"; lst.write_text("".join(f"file '{Path(f).resolve()}'\n" for f in g))
    build.run("-r", "30", "-f", "concat", "-safe", "0", "-i", str(lst), "-stream_loop", "-1", "-i", str(fx.dust_loop()),
        "-filter_complex", f"[1:v]format=gbrp[d];[0:v]format=gbrp[m];[m][d]{TEX}[v]", "-map", "[v]", "-an",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-x264-params", "open-gop=0", "-video_track_timescale", "15360", "-frames:v", str(n), "-movflags", "+faststart", str(o))
    subprocess.run([sys.executable, "scripts/retime.py", str(o)], check=True, capture_output=True)
    if packets(o) != n: sys.exit(f"{e}: chunk has {packets(o)} frames, expected {n}")
    sf.write_text(sig); print("encoded", e, n, flush=True); return o, n
fx.dust_loop()
with ThreadPoolExecutor(3) as pool: done = list(pool.map(chunk, groups))
if sum(n for _, n in done) != pos: sys.exit(f"chunks hold {sum(n for _, n in done)} frames, expected {pos}")
(CH / "all.txt").write_text("".join(f"file '{o.resolve()}'\n" for o, _ in done))
build.run("-f", "concat", "-safe", "0", "-i", str(CH / "all.txt"), "-i", str(v), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "output/sfx_bed.f32",
    "-filter_complex", AUD.replace("[2:a]", "[1:a]").replace("[3:a]", "[2:a]"), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "output/video_final.mp4")
if packets("output/video_final.mp4") != pos: sys.exit("joined video has the wrong number of frames")
build.run("-i", "output/video_final.mp4", "-vf", "scale=640:-2", "-c:v", "libx264", "-b:v", "105k", "-maxrate", "300k", "-bufsize", "900k", "-c:a", "aac", "-ac", "1", "-b:a", "40k", "-movflags", "+faststart", "output/video_final_preview.mp4")
Path("output/final_keys.json").write_text(json.dumps(starts)); print("saved output/video_final.mp4")
