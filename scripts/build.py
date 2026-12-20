#!/usr/bin/env python3
"""Build the video: one 1920x1080/30fps segment per shot (exact frame count), concat, voice at -14 LUFS.
usage: build.py [--upto SECONDS] [--only N,N,...] [--out output/video.mp4]
  --upto 60   render only shots that start before 60 s (first-minute preview)
  --only 3,7  re-render just these shots, then re-join (fixes never re-render the whole video)
Style per style-notes.md: 4:3 archive centred over a blurred copy of itself, DIN Condensed caps top-left,
white flash on a few cuts, no colour grades. Voice is the master: never cut or moved."""
import argparse, json, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

os.environ["PYTHONUTF8"] = "1"
os.environ["PATH"] = f"{Path.home()}/.local/bin:" + os.environ["PATH"]
ROOT = Path(__import__("os").environ.get("VIDEO_ROOT") or Path(__file__).resolve().parent.parent)  # parts/<entry>/ when run by part.py
os.chdir(ROOT); sys.path.insert(0, str(Path(__file__).resolve().parent))
B = Path("output/shots_build"); B.mkdir(parents=True, exist_ok=True)
W, H, FPS = 1920, 1080, 30
# Text style 4 "classic documentary serif" (locked on video 1): Baskerville Bold, title case, thin red rule.
# The Mac ships Baskerville as a .ttc collection that drawtext cannot index, so fx.ensure_fonts() saves single faces.
FONT = str(ROOT / "images/fx/fonts/Baskerville-Bold.ttf")
RULE = (206, 32, 41)
RED, BLUE = (175, 30, 45), (25, 33, 104)
# Per-video settings live in transcript/build.json (all keys optional; shot numbers as strings):
#  flash: [5, 13]                      quick white flash at these cuts
#  logo_crop: {"3": "crop=..."}        crop out a burned-in channel logo
#  photo_move: {"8": ["push", [x0,y0,x1,y1]], "16": ["pull", null]}   stills: zoompan move, optional crop box (fractions)
#  clip_move: {"21": "push"}           archive photos held still inside films: push | pull | pan
#  premade: {"14": "014_par.mp4"}      segments rendered by parallax.py / map_zoom.py into output/shots_build/
#  name_card: {"16": "GUY LAFLEUR"}    team-colour name bar; card_colors: [[175,30,45],[25,33,104]]
_cfg_path = Path("transcript/build.json")
CFG = json.loads(_cfg_path.read_text()) if _cfg_path.exists() else {}
FLASH = set(CFG.get("flash", []))
LOGO_CROP = {int(k): v for k, v in CFG.get("logo_crop", {}).items()}
PHOTO_MOVE = {int(k): (v[0], tuple(v[1]) if v[1] else None) for k, v in CFG.get("photo_move", {}).items()}
CLIP_MOVE = {int(k): v for k, v in CFG.get("clip_move", {}).items()}
PREMADE = {int(k): v for k, v in CFG.get("premade", {}).items()}
NAME_CARD = {int(k): v for k, v in CFG.get("name_card", {}).items()}
# Card effects (scripts/fx.py), used sparingly: about one shot in four, photos only for photo_card.
#  photo_card: {"8": {"tilt": -1.5, "drift": 1}}  photo (crop box from photo_move if any) or a clip frame ("at": seconds)
#  headline: {"5": {"label": "LAFLEUR", "lines": ["THAT PLAYER", "WAS REAL."]}}  words appear on the voice
#  paper: {"17": {"label": "LAFLEUR", "strips": ["A", "B", "C"], "red": [2]}}    strips drop in on their first word
#  count: {"7": [1, 5]}   the number in the caption counts up while it types on
#  texture: true          film dust + grain + soft vignette over the finished video
PHOTO_CARD = {int(k): v for k, v in CFG.get("photo_card", {}).items()}
HEADLINE = {int(k): v for k, v in CFG.get("headline", {}).items()}
PAPER = {int(k): v for k, v in CFG.get("paper", {}).items()}
COUNT = {int(k): v for k, v in CFG.get("count", {}).items()}
TEXTURE = CFG.get("texture", False)
if CFG.get("card_colors"):
    RED, BLUE = map(tuple, CFG["card_colors"])

shots = {s["n"]: s for s in json.loads(Path("transcript/shotlist.json").read_text())}
picks = {p["n"]: p for p in json.loads(Path("transcript/picks.json").read_text())["picks"]}


def run(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def active_crop(f):
    """Crop away black pillar/letterbox bars baked into the source."""
    r = subprocess.run(["ffmpeg", "-i", f, "-vf", "cropdetect=24:2:0", "-f", "null", "-"], capture_output=True, text=True).stderr
    c = [l.split("crop=")[1].split()[0] for l in r.splitlines() if "crop=" in l]
    iw, ih = map(int, subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", f], text=True).strip().split(","))
    if not c:
        return None
    w, h, x, y = map(int, c[-1].split(":"))
    if w < iw * 0.5 or h < ih * 0.7 or (w >= iw - 8 and h >= ih - 8):
        return None
    return f"crop={w}:{h}:{x}:{y}"


def caption_case(text):
    keep = {"B.C", "T.J", "GAA", "PIM", "NHL", "CTE", "WHA", "MVP", "HIV", "AIDS", "AA", "NCAA", "USA", "U.S."}  # acronyms stay in capitals
    return " ".join(w.upper() if w.upper().strip(".,") in keep else w if any(c.isupper() for c in w[2:]) and not w.isupper() else w[:1].upper() + w[1:].lower() for w in text.split(" "))


def text_filters(n, text, t0=0.12, typing=0.45):
    """Typed-on caption: Baskerville Bold, title case, soft shadow, top-left; a thin red rule appears when typed."""
    text = caption_case(text); out, k = [], len(text)
    typing = min(typing, max(0.15, shots[n]["frames"] / FPS * 0.3)); t0 = min(t0, shots[n]["frames"] / FPS * 0.08)  # very short shots: name readable at once
    td = B / "txt"; td.mkdir(exist_ok=True)
    states = [text[:i] for i in range(1, k + 1)]
    if n in COUNT:  # type up to the number, count it from c0 to c1, then type the rest
        c0, c1 = COUNT[n]; tok = str(c1); at = text.find(tok); pre, post = text[:at], text[at + len(tok):]
        vals = []
        for i in range(1, 13):
            v = str(round(c0 + (c1 - c0) * (1 - (1 - i / 12) ** 2)))
            if not vals or vals[-1] != v: vals.append(v)
        states = [pre[:i] for i in range(1, len(pre) + 1)] + [pre + v for v in vals] + [pre + tok + post[:i] for i in range(1, len(post) + 1)]
        typing = max(typing, 0.035 * len(states))
        k = len(states)
    for i in range(1, k + 1):
        tf = td / f"{n:03d}_{i:02d}.txt"; tf.write_text(states[i - 1])
        a = t0 + typing * (i - 1) / k; b = t0 + typing * i / k
        en = f"between(t,{a:.3f},{b:.3f})" if i < k else f"gte(t,{a:.3f})"
        out.append(f"drawtext=fontfile='{FONT}':textfile='{tf}':fontsize=104:fontcolor=white:x=110:y=84:"
                   f"shadowcolor=black@0.65:shadowx=5:shadowy=5:enable='{en}'")
    out.append(f"drawbox=x=114:y=214:w=300:h=6:color=0x{RULE[0]:02X}{RULE[1]:02X}{RULE[2]:02X}:t=fill:enable='gte(t,{t0 + typing:.3f})'")
    return out


NO_UPSCALE = set(map(int, CFG.get("no_upscale", [])))


def ai_restore(img, n):
    """Real-ESRGAN x4 (scripts/upscale.py): trim black borders, shrink to <=720 px long side, upscale 4x.
    Sharpens soft scans and small photos; cached in images/up/. build.json "no_upscale": [n] skips a shot."""
    if n in NO_UPSCALE:
        return img
    import hashlib, numpy as np
    a = np.asarray(img.convert("L")); ys, xs = np.where(a > 18)
    if len(xs):
        img = img.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    cache = Path("images/up"); cache.mkdir(parents=True, exist_ok=True)
    f = cache / (hashlib.sha1(img.tobytes() + str(img.size).encode()).hexdigest()[:16] + ".png")
    if not f.exists():
        import upscale
        k = min(1, 720 / max(img.size))
        sm = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
        Image.fromarray(upscale.up4(np.asarray(sm))).save(f)
    return Image.open(f).convert("RGB")


def blur_fill(img):
    """1920x1080 frame: image fitted to height over a blurred, darkened copy of itself (at 2x for smooth zooms)."""
    S = 2; bw, bh = W * S, H * S
    bg = img.copy(); r = max(bw / bg.width, bh / bg.height)
    bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1), Image.LANCZOS)
    bg = bg.crop(((bg.width - bw) // 2, (bg.height - bh) // 2, (bg.width - bw) // 2 + bw, (bg.height - bh) // 2 + bh))
    bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(60))).enhance(0.8)
    r = min(bw / img.width, bh / img.height); fg = img.resize((int(img.width * r), int(img.height * r)), Image.LANCZOS)
    bg.paste(fg, ((bw - fg.width) // 2, (bh - fg.height) // 2)); return bg


def name_card_png(n, text):
    """Classic serif name, lower left, soft shadow and a thin red rule (full-frame PNG, fades in)."""
    p = B / f"{n:03d}_card.png"; text = caption_case(text)
    f = ImageFont.truetype(FONT, 150)
    sh = Image.new("RGBA", (W, H)); ImageDraw.Draw(sh).text((128, 808), text, font=f, fill=(0, 0, 0, 170))
    im = sh.filter(ImageFilter.GaussianBlur(7)); d = ImageDraw.Draw(im)
    d.text((120, 800), text, font=f, fill="white"); d.rectangle((124, 975, 124 + int(f.getlength(text) * 0.45), 981), fill=RULE + (255,))
    im.save(p); return p


WORDS = json.loads(Path("transcript/words.json").read_text())


def words_in(n):
    s = shots[n]; return [w for w in WORDS if s["start"] - 0.05 <= w["start"] < s["end"] - 0.02]


def render_fx(n):
    """Card effects from scripts/fx.py; returns the rendered mp4 or None."""
    if not (n in PHOTO_CARD or n in HEADLINE or n in PAPER):
        return None
    import fx
    s, p = shots[n], picks.get(n, {}); F = s["frames"]; out = B / f"{n:03d}_fx.mp4"
    if n in PHOTO_CARD:
        c = PHOTO_CARD[n]
        if p["kind"] == "clip":
            fr = B / f"{n:03d}_cardsrc.png"; crop = None if c.get("trim") else active_crop(p["file"])
            run("-ss", str(c.get("at", 0.5)), "-i", p["file"], "-frames:v", "1", *(["-vf", crop] if crop else []), str(fr))
            img = Image.open(fr).convert("RGB")
        else:
            img = Image.open(p["file"]).convert("RGB")
            box = PHOTO_MOVE.get(n, (None, None))[1]
            if box:
                img = img.crop((int(box[0] * img.width), int(box[1] * img.height), int(box[2] * img.width), int(box[3] * img.height)))
        if c.get("trim"):  # extra crop (fractions) for film edges around a photo
            x0, y0, x1, y1 = c["trim"]; img = img.crop((int(x0 * img.width), int(y0 * img.height), int(x1 * img.width), int(y1 * img.height)))
        img = ai_restore(img, n)
        fx.photo_card(img, out, F, tilt=c.get("tilt", -1.5), drift=c.get("drift", 1), caption=bool(s.get("text")))
    elif n in HEADLINE:
        c = HEADLINE[n]; ws = [w["start"] for w in words_in(n)]
        fx.headline(out, F, c["label"], c["lines"], ws, s["start"])
    else:
        c = PAPER[n]; ws = words_in(n); times, k = [], 0
        for strip in c["strips"]:
            times.append(ws[min(k, len(ws) - 1)]["start"]); k += len(strip.split())
        fx.paper(out, F, c["label"], c["strips"], set(c.get("red", [])), times, s["start"])
    return out


def seg(n):
    s, p = shots[n], picks.get(n, {}); F = s["frames"]; out = B / f"{n:03d}.mp4"
    vf, inputs, extra = [], [], []
    fxo = render_fx(n)
    if fxo:
        inputs = ["-i", str(fxo)]
        vf = ["setsar=1"]
    elif n in PREMADE:
        inputs = ["-i", str(B / PREMADE[n])]
        vf = ["scale=1920:1080,setsar=1"]
    elif p["kind"] == "clip":
        f = p["file"]; inputs = ["-i", f]
        c = active_crop(f)
        pre = ",".join(x for x in [c, LOGO_CROP.get(n), f"setpts=(PTS-STARTPTS)/{p.get('speed', 1)}", f"fps={FPS}"] if x)
        vf = [f"{pre},split[a][b];[b]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=40,eq=brightness=-0.08[bg];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1"]
    else:  # photo or still: zoompan push/pull over a blurred fill
        move, box = PHOTO_MOVE[n]
        img = Image.open(p["file"]).convert("RGB")
        if box:
            img = img.crop((int(box[0] * img.width), int(box[1] * img.height), int(box[2] * img.width), int(box[3] * img.height)))
        img = ai_restore(img, n)
        frame = B / f"{n:03d}_frame.png"; blur_fill(img).save(frame)
        z = f"1+0.08*on/{F}" if move == "push" else f"1.08-0.08*on/{F}"
        inputs = ["-loop", "1", "-framerate", str(FPS), "-i", str(frame)]
        vf = [f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1"]
    chain = vf[0]
    if n in CLIP_MOVE:
        m = CLIP_MOVE[n]
        z = {"push": f"1+0.07*on/{F}", "pull": f"1.07-0.07*on/{F}", "pan": "1.07"}[m]
        x = f"(iw-iw/zoom)*on/{F}" if m == "pan" else "iw/2-(iw/zoom/2)"
        chain += f",zoompan=z='{z}':x='{x}':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1"
    if s.get("text") and n not in NAME_CARD:
        chain += "," + ",".join(text_filters(n, s["text"]))
    if n in FLASH:
        chain += ",fade=in:st=0:d=0.13:color=white"
    chain += f",tpad=stop_mode=clone:stop_duration=1,trim=end_frame={F},format=yuv420p"
    if n in NAME_CARD:
        inputs += ["-loop", "1", "-i", str(name_card_png(n, NAME_CARD[n]))]
        chain = f"[0:v]{chain}[v];[1:v]format=rgba,fade=in:st=0.1:d=0.35:alpha=1[nc];[v][nc]overlay=0:0:shortest=1"
    else:
        chain = f"[0:v]{chain}"
    run(*inputs, "-filter_complex", chain, "-frames:v", str(F), "-r", str(FPS), "-an",
        "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", str(out))
    got = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(out)]))
    print(f"shot {n:2d}: {got}/{F} frames" + ("" if got == F else "  <-- MISMATCH"))


def voice(upto):
    """Gain to -14 LUFS (measured on the whole voiceover) plus a -1 dBTP limiter. Never cut, only trimmed for a preview."""
    src = "script/voiceover.mp3"; t = ["-t", f"{upto:.3f}"] if upto else []
    r = subprocess.run(["ffmpeg", "-i", src, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    i = float([l for l in r.splitlines() if l.strip().startswith("I:")][-1].split()[1])
    af = f"aresample=192000,volume={-14 - i + 0.3:.2f}dB,alimiter=limit=0.85:level=false:attack=2:release=60,aresample=48000"
    out = B / "voice.m4a"; run("-i", src, *t, "-af", af, "-c:a", "aac", "-b:a", "192k", str(out)); return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--upto", type=float); ap.add_argument("--only"); ap.add_argument("--out", default="output/video.mp4")
    a = ap.parse_args()
    ns = [n for n in sorted(shots) if a.upto is None or shots[n]["start"] < a.upto]
    todo = [int(x) for x in a.only.split(",")] if a.only else ns
    import fx; fx.ensure_fonts()
    for n in todo:
        seg(n)
    end = shots[ns[-1]]["end"]
    lst = B / "concat.txt"; lst.write_text("".join(f"file '{n:03d}.mp4'\n" for n in ns))
    v = voice(end if a.upto else None)
    if TEXTURE:  # one re-encode of the joined video: dust (screen blend), fine grain, soft vignette
        import fx
        dust = fx.dust_loop()
        run("-f", "concat", "-safe", "0", "-i", str(lst), "-stream_loop", "-1", "-i", str(dust), "-i", str(v),
            "-filter_complex", "[1:v]format=gbrp[d];[0:v]format=gbrp[m];[m][d]blend=all_mode=screen:all_opacity=0.55,"
            "noise=alls=7:allf=t,vignette=angle=PI/5.5,format=yuv420p[v]",
            "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "copy",
            "-frames:v", str(sum(shots[n]["frames"] for n in ns)), "-movflags", "+faststart", a.out)
    else:
        run("-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(v), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
            "-movflags", "+faststart", "-shortest", a.out)
    print("saved", a.out, f"({len(ns)} shots, {sum(shots[n]['frames'] for n in ns)} frames, {end:.2f}s)")


if __name__ == "__main__":
    main()
