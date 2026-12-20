#!/usr/bin/env python3
"""Build one list entry on its own, in parts/<entry>/, from transcript/proposals/<entry>.json (no renumbering of other entries).
  part.py n05_hull [--only N,N] [--no-up]
Shots are numbered from 1 inside the part; times stay on the full voiceover's clock. Clips and stills are re-cut only when
their pick changed. Clips under 700 px tall are AI-upscaled. Output: output/part_<entry>.mp4 + _preview.mp4 + parts/<entry>/output/review/."""
import argparse, bisect, json, os, subprocess, sys
from pathlib import Path
MAIN = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("entry"); ap.add_argument("--only"); ap.add_argument("--no-up", action="store_true"); A = ap.parse_args()
os.environ["PATH"] = f"{Path.home()}/.local/bin:" + os.environ["PATH"]
R = MAIN / "parts" / A.entry
for d in ("transcript", "clips", "images", "output/shots_build"): (R / d).mkdir(parents=True, exist_ok=True)
for rel in ("clips/_search", "images/fx", "images/up", "script", "transcript/words.json"):
    if not rel.endswith(".json"): (MAIN / rel).mkdir(parents=True, exist_ok=True)
    if not (R / rel).exists(): (R / rel).symlink_to(MAIN / rel)
os.environ["VIDEO_ROOT"] = str(R); os.chdir(R)
J = lambda p: json.loads(Path(p).read_text())
W = lambda p, o: Path(p).write_text(json.dumps(o, indent=1, ensure_ascii=False))
prop = J(MAIN / f"transcript/proposals/{A.entry}.json"); beats = prop["beats"]; words = J("transcript/words.json")
src = {**J(MAIN / "transcript/picks.json")["sources"], **prop["sources"]}
fr = lambda t: round(float(t) * 30)
KEYS = ("photo_move", "photo_card", "headline", "paper", "count", "logo_crop", "clip_move")
shots, bb, picks, cfg = [], [], [], {k: {} for k in KEYS}
for i, b in enumerate(beats):
    n = i + 1; a, z = fr(b["start"]), fr(beats[i + 1]["start"] if i + 1 < len(beats) else prop["end"]); pk = b.get("pick") and {"in": 0, **b["pick"]}; fx = b.get("fx") or {}
    assert z > a, f"shot {n}: bad times"
    s = {"n": n, "start": a / 30, "end": z / 30, "frames": z - a, "line": " ".join(w["word"] for w in words if a / 30 - 0.05 <= w["start"] < z / 30 - 0.05),
         "idea": b.get("line", ""), "show": (pk or {}).get("what", "card"), "type": "shot" if pk else "card"}
    if b.get("text"): s["text"] = b["text"]
    shots.append(s); bb.append({**s, "must": b.get("must", {})})
    if pk: picks.append({"n": n, **{k: pk[k] for k in ("src", "in", "kind")}, "what": pk.get("what", ""), **({"end": pk["end"]} if pk.get("end") else {})})
    for k in KEYS:
        if k in fx: cfg[k][str(n)] = fx[k]
    if pk and pk["kind"] in ("still", "photo") and str(n) not in cfg["photo_move"]: cfg["photo_move"][str(n)] = ["push", None]
    if not pk and not ("headline" in fx or "paper" in fx): print(f"shot {n}: NO PICK AND NO CARD")
cfg["flash"] = [1]; cfg["texture"] = True
def cuts(f):
    c = Path(f.replace("_hq.mp4", "_cuts.txt")) if f.endswith("_hq.mp4") else Path(f).with_name(Path(f).stem + "_cuts.txt")
    if not c.exists():
        r = subprocess.run(["ffmpeg", "-i", f, "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
        c.write_text("\n".join(l.split("pts_time:")[1].split()[0] for l in r.splitlines() if "pts_time:" in l))
    return [0.0] + [float(x) for x in c.read_text().split()] + [1e9]
state = J("transcript/cut_state.json") if Path("transcript/cut_state.json").exists() else {}
changed = []
for p in picks:
    s = shots[p["n"] - 1]; need = s["frames"] / 30; f = src[p["src"]]["file"]; f = f if f.startswith("clips/_search") else str(MAIN / f); tag = f"{p['n']:03d}_{p['src']}"; t = float(p["in"])
    if p["kind"] == "clip":
        c = cuts(f); nxt = c[bisect.bisect_right(c, t + 0.05)]; dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
        nxt = float(p.get("end") or nxt)  # "end" overrides false cuts
        length = min(need, min(nxt, dur) - t); p.update(file=f"clips/{tag}.mp4", src_len=round(length, 3), speed=round(length / need, 3))
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", f, "-t", f"{length:.3f}", "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", "-y", p["file"]]
        if p["speed"] < 0.7: print(f"shot {p['n']}: SLOW {p['speed']} ({p['src']} {t}, cut at {nxt:.2f}, needs {need:.2f})")
    elif p["kind"] == "photo" or f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        p.update(file=f"images/{tag}_still.png", kind="still"); length = 0
        cmd = [sys.executable, "-c", "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2])", str(MAIN / f), p["file"]]
    else:
        p.update(file=f"images/{tag}_still.png"); length = 0
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", f, "-frames:v", "1", "-y", p["file"]]
    key = f"{p['src']}|{t}|{p['kind']}|{length:.3f}"
    if state.get(str(p["n"])) != key or not Path(p["file"]).exists():
        subprocess.run(cmd, check=True)
        if p["kind"] == "clip" and not A.no_up:
            h = int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height", "-of", "csv=p=0", p["file"]], text=True).strip().strip(","))
            if h < 700:
                up = p["file"].replace(".mp4", "_up.mp4")
                subprocess.run([sys.executable, str(MAIN / "scripts/upscale.py"), "clip", p["file"], up], check=True, capture_output=True); os.replace(up, p["file"])
        state[str(p["n"])] = key; changed.append(p["n"]); W("transcript/cut_state.json", state)
W("transcript/shotlist.json", shots); W("transcript/beats.json", bb); W("transcript/picks.json", {"sources": src, "picks": picks}); W("transcript/build.json", cfg)
subprocess.run([sys.executable, str(MAIN / "scripts/check_repeats.py"), "--from", "1", "--to", str(len(shots))])
sys.path.insert(0, str(MAIN / "scripts")); import build, fx
fx.ensure_fonts(); B = build.B
# render a shot again only when its pick, timing or effects changed
rs = J("transcript/render_state.json") if Path("transcript/render_state.json").exists() else {}
force = {int(x) for x in A.only.split(",")} if A.only else set()
for s in shots:
    n = s["n"]; sig = json.dumps([s["start"], s["frames"], s.get("text"), next((p for p in picks if p["n"] == n), None), {k: cfg[k].get(str(n)) for k in KEYS}], sort_keys=True)
    if n in force or n in changed or rs.get(str(n)) != sig or not (B / f"{n:03d}.mp4").exists():
        build.seg(n); rs[str(n)] = sig; W("transcript/render_state.json", rs)
lst = B / "concat.txt"; lst.write_text("".join(f"file '{s['n']:03d}.mp4'\n" for s in shots))
v = B / "voice.m4a"
if not v.exists(): build.voice(None)
t0, N = shots[0]["start"], sum(s["frames"] for s in shots); out = MAIN / f"output/part_{A.entry}.mp4"
build.run("-f", "concat", "-safe", "0", "-i", str(lst), "-stream_loop", "-1", "-i", str(fx.dust_loop()), "-ss", f"{t0:.3f}", "-t", f"{N / 30:.3f}", "-i", str(v),
    "-filter_complex", "[1:v]format=gbrp[d];[0:v]format=gbrp[m];[m][d]blend=all_mode=screen:all_opacity=0.55,noise=alls=7:allf=t,vignette=angle=PI/5.5,format=yuv420p[v]",
    "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", "-frames:v", str(N), "-movflags", "+faststart", str(out))
build.run("-i", str(out), "-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out).replace(".mp4", "_preview.mp4"))
subprocess.run([sys.executable, str(MAIN / "scripts/review_sheet.py"), "--video", str(out)], env={**os.environ, "PART_OFFSET": str(t0)})
print("saved", out, len(shots), "shots", f"{N / 30:.2f}s")
