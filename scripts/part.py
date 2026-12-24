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
(MAIN / "output").mkdir(exist_ok=True)
for rel in ("clips/_search", "images/fx", "images/up", "script", "transcript/words.json"):
    if not rel.endswith(".json"): (MAIN / rel).mkdir(parents=True, exist_ok=True)
    if not (R / rel).exists(): (R / rel).symlink_to(MAIN / rel)
os.environ["VIDEO_ROOT"] = str(R); os.chdir(R)
J = lambda p: json.loads(Path(p).read_text())
W = lambda p, o: Path(p).write_text(json.dumps(o, indent=1, ensure_ascii=False))
prop = J(MAIN / f"transcript/proposals/{A.entry}.json"); beats = prop["beats"]; words = J("transcript/words.json")
src = {**J(MAIN / "transcript/picks.json")["sources"], **prop["sources"]}
import bisect
fr = lambda t: round(float(t) * 30)
def cuts(f):
    c = Path(f.replace("_hq.mp4", "_cuts.txt")) if f.endswith("_hq.mp4") else Path(f).with_name(Path(f).stem + "_cuts.txt")
    if not c.exists():
        r = subprocess.run(["ffmpeg", "-i", f, "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
        c.write_text("\n".join(l.split("pts_time:")[1].split()[0] for l in r.splitlines() if "pts_time:" in l))
    return [0.0] + [float(x) for x in c.read_text().split()] + [1e9]
KEYS = ("photo_move", "photo_card", "headline", "paper", "count", "logo_crop", "clip_move", "cap", "punch", "trans", "freeze", "entry_card", "parallax", "sound", "split", "mood", "neon", "sign", "card", "over")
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
    if not pk and not ("headline" in fx or "paper" in fx or "split" in fx or "sign" in fx or "card" in fx): print(f"shot {n}: NO PICK AND NO CARD")
cfg["flash"] = [] if "1" in cfg["entry_card"] else [1]; cfg["texture"] = True
cfg["color"] = prop.get("color")  # team colour of this entry, used by the evidence cards
cfg["no_upscale"] = prop.get("no_upscale", [])  # plan "no_upscale": [n] = photo already sharp, leave it alone
# ---- frames grabbed from low-res TV footage are not held still: play the footage itself when the shot allows (user, 2026-12-21)
for p in picks:
    f = src[p["src"]]["file"]
    if p["kind"] != "still" or f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) or src[p["src"]].get("keep_still"): continue
    f = f if f.startswith("clips/_search") else str(MAIN / f); t = float(p["in"]); need = shots[p["n"] - 1]["frames"] / 30
    c = cuts(f); nxt = c[bisect.bisect_right(c, t + 0.05)]
    pm = cfg["photo_move"].get(str(p["n"])); box = pm[1] if isinstance(pm, list) and len(pm) > 1 else None
    plan_fx = (beats[p["n"] - 1].get("fx") or {})
    if box or "card" in plan_fx or "photo_card" in plan_fx or "parallax" in plan_fx: continue  # framed or carded on purpose
    if nxt - t >= need * 0.72 or nxt - t >= 2.2:
        span = min(need, nxt - t)  # only if the footage really moves (a photo filmed in a documentary stays a still)
        r = subprocess.run(["ffmpeg", "-ss", f"{t:.3f}", "-t", f"{span:.3f}", "-i", f, "-vf", "scale=320:-2,freezedetect=n=0.003:d=0.5", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
        frozen = sum(float(x.split("freeze_duration:")[1].split()[0]) for x in r.splitlines() if "freeze_duration:" in x)
        if "freeze_start" in r and "freeze_end" not in r.split("freeze_start")[-1]: frozen += span - float(r.split("freeze_start:")[-1].split()[0])
        if frozen > span * 0.4: continue
        p["kind"] = "clip"
        for k in ("photo_move", "photo_card", "parallax"): cfg[k].pop(str(p["n"]), None)
# ---- variety (competitor study 2026-12-21): filled in automatically where the plan says nothing
CARDS = ("headline", "paper", "entry_card", "punch", "split", "sign", "card")
cfg["entry_style"] = prop.get("entry_style", "panel")  # "neon" = video 4 look, only when the plan asks for it
iscard = lambda n: any(str(n) in cfg[k] for k in CARDS + ("photo_card",))
import re
for s in shots:  # caption style from the caption itself
    n = str(s["n"]); t = s.get("text")
    if t and n not in cfg["cap"]:
        cfg["cap"][n] = prop.get("number_cap", "stamp") if re.search(r"\d", t) else "tag" if len(t.split()) <= 3 and all(w[:1].isupper() for w in t.split()) and s["n"] > 1 else "top"
k = 0
for s in shots:  # about half of the plain stills become photo cards (never two cards in a row)
    n = s["n"]; pk = next((p for p in picks if p["n"] == n), None)
    if n == 1 or not pk or pk["kind"] not in ("still", "photo") or iscard(n) or str(n) in cfg["over"] or str(n) in cfg["parallax"] or iscard(n - 1): continue
    k += 1
    if k % 2 == 1:
        cfg["photo_card"][str(n)] = {"tilt": (-1.6, 1.4)[k // 2 % 2], "drift": (1, -1)[k // 2 % 2]}
gap, rot = 0, ["whip", "leak", "whip", "dip"]
for s in shots:  # a designed transition about every 5 shots
    n = s["n"]; gap += 1
    if str(n) in cfg["trans"]: gap = 0; continue
    if n > 1 and gap >= 5 and not any(str(n) in cfg[k] for k in ("headline", "paper", "entry_card", "card", "over")):
        cfg["trans"][str(n)] = rot[0]; rot = rot[1:] + rot[:1]; gap = 0
    elif n > 1 and any(str(n) in cfg[k] for k in ("headline", "paper")) and str(n) not in cfg["trans"]:
        cfg["trans"][str(n)] = "glitch"; gap = 0
share = sum(s["frames"] for s in shots if any(str(s["n"]) in cfg[k] for k in ("card", "headline", "paper", "sign", "entry_card"))) / sum(s["frames"] for s in shots)
print(f"full-screen graphics: {share:.0%} of this part" + ("  <-- over 35%, swap some for footage" if share > 0.35 else ""))
for a, b in zip(shots, shots[1:]):
    if str(a["n"]) in cfg["card"] and str(b["n"]) in cfg["card"]: print(f"shots {a['n']}, {b['n']}: two evidence cards in a row, put footage between them")
state = J("transcript/cut_state.json") if Path("transcript/cut_state.json").exists() else {}
changed = []
for p in picks:
    s = shots[p["n"] - 1]; need = s["frames"] / 30; f = src[p["src"]]["file"]; f = f if f.startswith("clips/_search") else str(MAIN / f); tag = f"{p['n']:03d}_{p['src']}"; t = float(p["in"])
    if p["kind"] == "clip":
        c = cuts(f); nxt = c[bisect.bisect_right(c, t + 0.05)]; dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
        nxt = float(p.get("end") or nxt)  # "end" overrides false cuts
        b = beats[p["n"] - 1]; slow = float(b["pick"].get("slow", 1)); fz = (b.get("fx") or {}).get("freeze")
        need_src = (fz["at"] if fz else need) * slow
        length = min(need_src, min(nxt, dur) - t); p.update(file=f"clips/{tag}.mp4", src_len=round(length, 3), speed=round(length / (fz["at"] if fz else need), 3))
        if slow < 1: p["slow"] = slow
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", f, "-t", f"{length:.3f}", "-c:a", "aac", "-b:a", "160k", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", "-y", p["file"]]
        if p["speed"] < 0.7 and not p.get("slow"): print(f"shot {p['n']}: SLOW {p['speed']} ({p['src']} {t}, cut at {nxt:.2f}, needs {need:.2f})")
    elif p["kind"] == "photo" or f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        p.update(file=f"images/{tag}_still.png", kind="still"); length = 0
        cmd = [sys.executable, "-c", "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2])", str(MAIN / f), p["file"]]
    else:
        p.update(file=f"images/{tag}_still.png"); length = 0
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", f, "-frames:v", "1", "-y", p["file"]]
    key = f"{p['src']}|{t}|{p['kind']}|{length:.3f}|a"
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
for n, mv in cfg["parallax"].items():  # 2.5D move for hero photos (Depth Anything V2 Small)
    pk = next(p for p in picks if p["n"] == int(n)); s = shots[int(n) - 1]; o = Path(f"output/shots_build/{int(n):03d}_par.mp4")
    sig = f"{pk['file']}|{mv}|{s['frames']}"; sf = o.with_suffix(".sig")
    if not o.exists() or not sf.exists() or sf.read_text() != sig:
        subprocess.run([sys.executable, str(MAIN / "scripts/parallax.py"), pk["file"], str(o), "--move", mv, "--seconds", f"{s['frames'] / 30 + 0.2:.3f}"], check=True)
        sf.write_text(sig)
    cfg.setdefault("premade", {})[n] = o.name
W("transcript/build.json", cfg)
sys.path.insert(0, str(MAIN / "scripts")); import build, fx
fx.ensure_fonts(); B = build.B
# render a shot again only when its pick, timing or effects changed
rs = J("transcript/render_state.json") if Path("transcript/render_state.json").exists() else {}
force = {int(x) for x in A.only.split(",")} if A.only else set()
for s in shots:
    n = s["n"]; sig = json.dumps([s["start"], s["frames"], s.get("text"), next((p for p in picks if p["n"] == n), None), {k: cfg[k].get(str(n)) for k in KEYS if k not in ("sign", "card", "over") or str(n) in cfg[k]}, 3 if str(n) in cfg["entry_card"] else 2] + ([cfg["color"]] if str(n) in cfg["card"] or str(n) in cfg["over"] else []), sort_keys=True)
    if n in force or n in changed or rs.get(str(n)) != sig or not (B / f"{n:03d}.mp4").exists():
        build.seg(n); rs[str(n)] = sig; W("transcript/render_state.json", rs)
lst = B / "concat.txt"; lst.write_text("".join(f"file '{s['n']:03d}.mp4'\n" for s in shots))
v = B / "voice.m4a"
if not v.exists(): build.voice(None)
t0, N = shots[0]["start"], sum(s["frames"] for s in shots); out = MAIN / f"output/part_{A.entry}.mp4"
# ---- sound layer: synthesised whooshes/impacts/paper on the effects, and the clip's own sound on "sound" shots
import numpy as np
SR = 48000; bed = np.zeros((int(N / 30 * SR) + SR, 2), np.float32)
def dec(f, af=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), *(["-af", af] if af else []), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)
def add(t, a, gain_db):
    i = int(max(0, t) * SR); a = a[: max(0, len(bed) - i)] * 10 ** (gain_db / 20); bed[i:i + len(a)] += a
def lufs_of(a):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"], input=a.tobytes(), capture_output=True).stderr.decode()
    try: return float(re.findall(r"I:\s+(-?[\d.]+)", r)[-1])
    except Exception: return -70.0
for s in shots:
    n = str(s["n"]); rel = s["start"] - t0
    tr = cfg["trans"].get(n)
    if tr == "whip": add(rel - 0.22, dec(fx.sfx("whoosh")), -16)
    if tr == "leak": add(rel - 0.3, dec(fx.sfx("swish")), -20)
    if tr == "glitch": add(rel - 0.02, dec(fx.sfx("glitch")), -22)
    if n in cfg["sign"]: add(rel + cfg["sign"][n]["at"][0], dec(fx.sfx("glitch")), -20); add(rel + 0.02, dec(fx.sfx("impact")), -20)
    cd = cfg["card"].get(n) or cfg["over"].get(n)
    if cd:  # evidence cards: board thump, paper for ticket/ledger, marker swish for news/circle
        snd, lv = {"led": ("impact", -20), "score": ("impact", -20), "ticket": ("paper", -19), "ledger": ("paper", -19), "news": ("swish", -20), "circle": ("swish", -20)}.get(cd["type"], ("whoosh", -24))
        at = cd.get("at"); add(rel + (at if isinstance(at, (int, float)) else 0.05), dec(fx.sfx(snd)), lv)
    if n in cfg["entry_card"]: add(rel, dec(fx.sfx("hit")), -12); add(rel - 0.45, dec(fx.sfx("whoosh")), -18)
    if n in cfg["photo_card"]: add(rel + 0.02, dec(fx.sfx("paper")), -24)
    if n in cfg["paper"]: add(rel + 0.15, dec(fx.sfx("paper")), -20)
    if n in cfg["headline"] or n in cfg["punch"]: add(rel + 0.05, dec(fx.sfx("impact")), -20)
    if n in cfg["freeze"]: add(rel + cfg["freeze"][n]["at"], dec(fx.sfx("impact")), -12)
    if n in cfg["sound"]:
        pk = next(p for p in picks if p["n"] == int(n)); sp = pk.get("speed", 1)
        a = dec(pk["file"], f"atempo={max(0.5, min(2, sp))}" if abs(sp - 1) > 0.02 else None)
        lv = cfg["sound"][n] if isinstance(cfg["sound"][n], (int, float)) and not isinstance(cfg["sound"][n], bool) else -26
        if len(a) > SR // 10:
            m = len(a); fade = min(m // 3, SR // 6); a = a.copy(); a[:fade] *= np.linspace(0, 1, fade)[:, None]; a[-fade:] *= np.linspace(1, 0, fade)[:, None]
            dur = s["frames"] / 30 if n not in cfg["freeze"] else cfg["freeze"][n]["at"]; a = a[: int(dur * SR)]
            add(rel, a, lv - lufs_of(a))
bed = np.clip(bed, -0.95, 0.95); bp = Path("output/fxbed.f32"); bed[: int(N / 30 * SR)].tofile(bp)
build.run("-r", "30", "-f", "concat", "-safe", "0", "-i", str(lst), "-stream_loop", "-1", "-i", str(fx.dust_loop()), "-ss", f"{t0:.3f}", "-t", f"{N / 30:.3f}", "-i", str(v),
    "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(bp),
    "-filter_complex", "[1:v]format=gbrp[d];[0:v]format=gbrp[m];[m][d]blend=all_mode=screen:all_opacity=0.55,noise=alls=7:allf=t,vignette=angle=PI/5.5,format=yuv420p[v];"
    "[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0[vo];[vo][3:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89:level=false[a]",
    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", "-frames:v", str(N), "-movflags", "+faststart", str(out))
build.run("-i", str(out), "-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out).replace(".mp4", "_preview.mp4"))
subprocess.run([sys.executable, str(MAIN / "scripts/review_sheet.py"), "--video", str(out)], env={**os.environ, "PART_OFFSET": str(t0)})
print("saved", out, len(shots), "shots", f"{N / 30:.2f}s")
