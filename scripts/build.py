#!/usr/bin/env python3
"""Build the video: one 1920x1080/30fps segment per shot (exact frame count), concat, voice at -14 LUFS.
usage: build.py [--upto SECONDS] [--only N,N,...] [--out output/video.mp4]
  --upto 60   render only shots that start before 60 s (first-minute preview)
  --only 3,7  re-render just these shots, then re-join (fixes never re-render the whole video)
Style per style-notes.md: 4:3 archive centred over a blurred copy of itself, DIN Condensed caps top-left,
white flash on a few cuts, no colour grades. Voice is the master: never cut or moved."""
import argparse, json, os, re, subprocess, sys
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
# Variety (competitor study 2026-12-21):
#  cap: {"4": "stamp"}     caption style: top (classic, top-left), stamp (date/number in a dark box), tag (lower-left name tag),
#                          punch (big centred phrase over the darkened, blurred shot; words on the voice; "red" word index)
#  punch: {"4": {"text": "ONE PUNCH.", "red": [1]}}
#  trans: {"9": "whip"}    transition into the shot: whip | leak | dip | glitch
#  freeze: {"13": {"at": 1.2, "circle": [0.5, 0.45]}}  clip plays, then freezes in black and white with a flash and a push-in
#  entry_card: {"1": {"num": 4, "name": "...", "sub": "...", "color": [0,32,91]}}  team-colour number card
CAP = {int(k): v for k, v in CFG.get("cap", {}).items()}
SPLIT = {int(k): v for k, v in CFG.get("split", {}).items()}   # three-panel split screen
SIGN = {int(k): v for k, v in CFG.get("sign", {}).items()}     # full-screen neon sign: {"lines": [["GOOSE", "pink"], ...], "at": [0.1, 0.6]}
MOOD = {int(k): v for k, v in CFG.get("mood", {}).items()}     # "cold" or "bw" look with a heavy vignette
CARD = {int(k): v for k, v in CFG.get("card", {}).items()}     # evidence cards (scripts/presets.py): led, score, ticket, quote, facts, news, ledger, table
OVER = {int(k): v for k, v in CFG.get("over", {}).items()}     # overlays on footage (scripts/presets.py): led, ticket, circle
MAIN_DIR = Path(__file__).resolve().parent.parent
PUNCH = {int(k): v for k, v in CFG.get("punch", {}).items()}
TRANS = {int(k): v for k, v in CFG.get("trans", {}).items()}
FREEZE = {int(k): v for k, v in CFG.get("freeze", {}).items()}
ENTRY = {int(k): v for k, v in CFG.get("entry_card", {}).items()}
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
    keep = {"B.C", "T.J", "GAA", "PIM", "NHL", "CTE", "WHA", "MVP", "HIV", "AIDS", "AA", "NCAA", "USA", "U.S.", "U.S", "L.A", "L.A.", "GM", "AHL", "ECHL"}  # acronyms stay in capitals
    return " ".join(w.upper() if w.upper().strip(".,") in keep else w if any(c.isupper() for c in w[2:]) and not w.isupper() else w[:1].upper() + w[1:].lower() for w in text.split(" "))


def shot_frame(n):
    """A 1920x1080 PIL frame close to what the viewer sees at the start of shot n (for caption contrast)."""
    p = picks.get(n, {}); f = B / f"{n:03d}_probe.png"
    try:
        if p.get("kind") == "clip":
            run("-ss", "0.3", "-i", p["file"], "-frames:v", "1", "-vf", f"scale={W}:{H}", str(f))
        else:
            Image.open(p["file"]).convert("RGB").resize((W, H)).save(f)
        return Image.open(f).convert("L")
    except Exception:
        return None


def busy(n, box):
    """Mean brightness (0-255) of a region of the shot's first frame; 128 when unknown."""
    im = shot_frame(n)
    if im is None: return 128
    import numpy as np
    a = np.asarray(im.crop(box)).astype(float); return a.mean()


def split_inputs(n):
    """Three-panel split screen: SPLIT[n] = [{"file", "in", "x": 0.5 (which part of the width to show)}, ...]."""
    ins, ch, F = [], [], shots[n]["frames"]; k = len(SPLIT[n]); pw = (W - 8 * (k - 1)) // k // 2 * 2
    for i, c in enumerate(SPLIT[n]):
        f = str(Path(c["file"]) if Path(c["file"]).is_absolute() else MAIN_DIR / c["file"]); im = f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        ins += (["-loop", "1", "-framerate", str(FPS), "-t", f"{F / FPS + 0.5:.3f}", "-i", f] if im else ["-ss", str(c.get("in", 0)), "-t", f"{F / FPS + 0.3:.3f}", "-i", f])
        crop = f"crop=iw*{c['box'][2] - c['box'][0]}:ih*{c['box'][3] - c['box'][1]}:iw*{c['box'][0]}:ih*{c['box'][1]}," if c.get("box") else ""
        ch.append(f"[{i}:v]{crop}scale={pw}:{H}:force_original_aspect_ratio=increase,crop={pw}:{H}:(iw-{pw})*{c.get('x', 0.5)}:(ih-{H})*{c.get('y', 0.5)},"
                  f"fps={FPS},setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=10,pad={pw + (8 if i < k - 1 else 0)}:{H}:0:0:0xFF2D95[p{i}]")
    return ins, ";".join(ch) + ";" + "".join(f"[p{i}]" for i in range(k)) + f"hstack=inputs={k},scale={W}:{H},setsar=1"


def text_filters(n, text, t0=0.12, typing=0.45):
    style = CAP.get(n, "top")
    if style in ("stamp", "tag"):
        return styled_caption(n, caption_case(text), style, t0, typing)
    out = classic_caption(n, text, t0, typing)
    f = ImageFont.truetype(FONT, 104); w = int(f.getlength(caption_case(text)))
    if busy(n, (90, 60, min(W, 140 + w), 240)) > 120:  # light background: dark backing behind the caption
        out.insert(0, f"drawbox=x=80:y=56:w={w + 70}:h=180:color=black@0.5:t=fill:enable='gte(t,{t0:.3f})'")
    return out


def styled_caption(n, text, style, t0, typing):
    """stamp: small caps-ish date/number in a dark box with a red bar (top-left). tag: lower-left name tag with a gold rule."""
    td = B / "txt"; td.mkdir(exist_ok=True); out = []; k = len(text)
    typing = min(typing, max(0.15, shots[n]["frames"] / FPS * 0.3))
    if style == "stamp":
        fs, x, y = 66, 128, 92; f = ImageFont.truetype(FONT, fs); w = int(f.getlength(text))
        out.append(f"drawbox=x=96:y=72:w={w + 64}:h={fs + 44}:color=black@0.62:t=fill:enable='gte(t,{t0:.3f})'")
        out.append(f"drawbox=x=96:y=72:w=10:h={fs + 44}:color=0x{RULE[0]:02X}{RULE[1]:02X}{RULE[2]:02X}:t=fill:enable='gte(t,{t0:.3f})'")
        col = "0xF5F0E6"
    else:
        fs, x, y = 86, 128, H - 236; f = ImageFont.truetype(FONT, fs); w = int(f.getlength(text))
        out.append(f"drawbox=x=0:y={y - 40}:w={w + 260}:h={fs + 90}:color=black@0.55:t=fill:enable='gte(t,{t0:.3f})'")
        out.append(f"drawbox=x=128:y={y - 22}:w={min(w, 420)}:h=5:color=0xD6AA5A:t=fill:enable='gte(t,{t0:.3f})'")
        col = "white"
    for i in range(1, k + 1):
        tf = td / f"{n:03d}_{style}_{i:02d}.txt"; tf.write_text(text[:i])
        a = t0 + typing * (i - 1) / k; b = t0 + typing * i / k
        en = f"between(t,{a:.3f},{b:.3f})" if i < k else f"gte(t,{a:.3f})"
        out.append(f"drawtext=fontfile='{FONT}':textfile='{tf}':fontsize={fs}:fontcolor={col}:x={x}:y={y}:"
                   f"shadowcolor=black@0.6:shadowx=3:shadowy=3:enable='{en}'")
    return out


def punch_filters(n):
    """Big centred phrase over the shot (which is darkened and blurred); words appear on the voice, one word in red."""
    c = PUNCH[n]; words = c["text"].split(); red = set(c.get("red", []))
    f = ImageFont.truetype(str(ROOT / "images/fx/fonts/Baskerville-BoldItalic.ttf"), c.get("size", 150))
    lines, cur = [], []
    for wd in words:
        if cur and f.getlength(" ".join(cur + [wd])) > W * 0.78: lines.append(cur); cur = []
        cur.append(wd)
    lines.append(cur)
    ws = [w["start"] - shots[n]["start"] for w in words_in(n)] or [0.2]
    ws = ([ws[0]] * max(0, len(words) - len(ws)) + ws)[-len(words):]  # the phrase is the end of the line
    lh = int(f.size * 1.18); y = (H - lh * len(lines)) // 2; t1 = max(0.0, ws[0] - 0.25); out = [f"gblur=sigma=14:enable='gte(t,{t1:.3f})'", f"eq=brightness=-0.28:saturation=0.6:enable='gte(t,{t1:.3f})'"]
    td = B / "txt"; td.mkdir(exist_ok=True); idx = 0
    for li, ln in enumerate(lines):
        x = (W - f.getlength(" ".join(ln))) / 2
        for wd in ln:
            tf = td / f"{n:03d}_p{idx:02d}.txt"; tf.write_text(wd); t = max(0.05, ws[idx] - 0.04)
            col = "0xCE2029" if idx in red else "0xF5F0E6"
            out.append(f"drawtext=fontfile='{f.path}':textfile='{tf}':fontsize={f.size}:fontcolor={col}:x={x:.0f}:y={y + li * lh}:"
                       f"shadowcolor=black@0.7:shadowx=6:shadowy=6:alpha='min(1,(t-{t:.3f})/0.12)':enable='gte(t,{t:.3f})'")
            x += f.getlength(wd + " "); idx += 1
    return out


def classic_caption(n, text, t0=0.12, typing=0.45):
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


def circle_png(n, c):
    """Red hand-drawn ring around a point (fractions of the frame) for freeze frames."""
    p = B / f"{n:03d}_circle.png"; im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    cx, cy = c[0] * W, c[1] * H; r = c[2] * H if len(c) > 2 else 150
    for k, wd in ((0, 12), (6, 7)):
        d.ellipse((cx - r - k, cy - r * 0.9 + k, cx + r + k, cy + r * 0.9 - k), outline=RULE + (255,), width=wd)
    im.save(p); return p


WORDS = json.loads(Path("transcript/words.json").read_text())


def words_in(n):
    s = shots[n]; return [w for w in WORDS if s["start"] - 0.05 <= w["start"] < s["end"] - 0.02]


def shot_media(n):
    """The shot's pick as PIL frames for framed pictures: every frame of a clip, or the one (cropped) still."""
    p, F = picks.get(n), shots[n]["frames"]
    if not p: return None
    if p.get("kind") == "clip":
        crop = active_crop(p["file"]); sp = p.get("speed", 1)
        vf = ",".join(x for x in [crop, LOGO_CROP.get(n), f"setpts=(PTS-STARTPTS)/{sp}", f"fps={FPS}", "scale=1080:-2"] if x)
        probe = B / f"{n:03d}_cardsrc.png"; run("-i", p["file"], "-vf", vf, "-frames:v", "1", str(probe)); w, h = Image.open(probe).size
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", p["file"], "-vf", vf, "-frames:v", str(F), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        return [Image.frombytes("RGB", (w, h), r.stdout[k * w * h * 3:(k + 1) * w * h * 3]) for k in range(len(r.stdout) // (w * h * 3))]
    img = Image.open(p["file"]).convert("RGB"); box = PHOTO_MOVE.get(n, (None, None))[1]
    if box: img = img.crop((int(box[0] * img.width), int(box[1] * img.height), int(box[2] * img.width), int(box[3] * img.height)))
    return [img if CARD.get(n, {}).get("type") == "news" else ai_restore(img, n)]  # the sharpener would redraw newspaper letters


def render_fx(n):
    """Card effects from scripts/fx.py; returns the rendered mp4 or None."""
    if not (n in PHOTO_CARD or n in HEADLINE or n in PAPER or n in ENTRY or n in SIGN or n in CARD):
        return None
    import fx
    s, p = shots[n], picks.get(n, {}); F = s["frames"]; out = B / f"{n:03d}_fx.mp4"
    if n in CARD:
        import presets
        c = CARD[n]; T = F / FPS
        if T < presets.MIN[c["type"]]: print(f"shot {n}: {c['type']} card has only {T:.1f}s, too short to read (needs {presets.MIN[c['type']]}s)")
        presets.CARDS[c["type"]](out, F, c, tuple(c.get("color") or CFG.get("color") or RED), media=shot_media(n), words=words_in(n), t0=s["start"])
        return out
    if n in SIGN:
        c = SIGN[n]; fx.neon_sign(out, F, c["lines"], c["at"], c.get("color", (90, 20, 110)))
        return out
    if n in ENTRY:
        c = ENTRY[n]; img = None
        if p.get("kind") == "clip":
            crop = active_crop(p["file"]); sp = p.get("speed", 1)
            vf = ",".join(x for x in [crop, LOGO_CROP.get(n), f"setpts=(PTS-STARTPTS)/{sp}", f"fps={FPS}", "scale=720:-2"] if x)
            probe = B / f"{n:03d}_cardsrc.png"; run("-i", p["file"], "-vf", vf, "-frames:v", "1", str(probe)); w, h = Image.open(probe).size
            r = subprocess.run(["ffmpeg", "-v", "error", "-i", p["file"], "-vf", vf, "-frames:v", str(F), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
            img = [Image.frombytes("RGB", (w, h), r.stdout[k * w * h * 3:(k + 1) * w * h * 3]) for k in range(len(r.stdout) // (w * h * 3))]
        elif p:
            img = Image.open(p["file"]).convert("RGB"); box = PHOTO_MOVE.get(n, (None, None))[1]
            if box: img = img.crop((int(box[0] * img.width), int(box[1] * img.height), int(box[2] * img.width), int(box[3] * img.height)))
        (fx.neon_entry if CFG.get("entry_style") == "neon" else fx.entry_card)(img, out, F, c["num"], c["name"], c.get("sub", ""), c.get("color", [25, 33, 104]))
        return out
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
    fxo = render_fx(n); nin = 1
    if n in SPLIT:
        inputs, g = split_inputs(n); vf = [g]; nin = len(SPLIT[n])
    elif fxo:
        inputs = ["-i", str(fxo)]
        vf = ["setsar=1"]
    elif n in PREMADE:
        inputs = ["-i", str(B / PREMADE[n])]
        vf = ["scale=1920:1080,setsar=1"]
    elif p["kind"] == "clip":
        f = p["file"]; inputs = ["-i", f]
        c = active_crop(f)
        sp = p.get('speed', 1); fz = FREEZE.get(n)
        pre = ",".join(x for x in [c, LOGO_CROP.get(n), f"setpts=(PTS-STARTPTS)/{sp}", f"fps={FPS}",
                                   "minterpolate=fps=30:mi_mode=blend" if sp < 0.8 else None,
                                   f"trim=end={fz['at']:.3f},setpts=PTS-STARTPTS" if fz else None] if x)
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
    if n in FREEZE:  # freeze frame: black and white, white flash, slow push-in from the freeze point
        at = FREEZE[n]["at"]; af = int(at * FPS)
        chain += (f",tpad=stop_mode=clone:stop_duration=10,hue=s=0:enable='gte(t,{at:.3f})',"
                  f"zoompan=z='if(gte(on,{af}),1+0.14*min(1,(on-{af})/{max(1, F - af)}),1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
                  f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.85:t=fill:enable='between(t,{at:.3f},{at + 0.07:.3f})'")
    if n in MOOD:  # sad or dark moments: cold (blue, drained) or bw, with a heavy vignette
        chain += {"cold": ",eq=saturation=0.35:brightness=-0.05:contrast=1.08,colorbalance=bs=0.12:bm=0.07:rm=-0.05,vignette=angle=PI/3.6",
                  "bw": ",hue=s=0,eq=brightness=-0.03:contrast=1.12,vignette=angle=PI/3.6"}[MOOD[n]]
    if n in PUNCH:
        chain += "," + ",".join(punch_filters(n))
    if n in CLIP_MOVE:
        m = CLIP_MOVE[n]
        z = {"push": f"1+0.07*on/{F}", "pull": f"1.07-0.07*on/{F}", "pan": "1.07"}[m]
        x = f"(iw-iw/zoom)*on/{F}" if m == "pan" else "iw/2-(iw/zoom/2)"
        chain += f",zoompan=z='{z}':x='{x}':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1"
    if s.get("text") and n not in CARD and n not in NAME_CARD and n not in PUNCH and n not in ENTRY and CAP.get(n) != "neon":
        chain += "," + ",".join(text_filters(n, s["text"]))
    if n in FLASH:
        chain += ",fade=in:st=0:d=0.13:color=white"
    tr = TRANS.get(n)
    if tr == "whip":
        chain += ",gblur=sigma=70:sigmaV=0.01:enable='lt(t,0.1)',gblur=sigma=22:sigmaV=0.01:enable='between(t,0.1,0.2)'"
    elif tr == "dip":
        chain += ",fade=in:st=0:d=0.3"
    elif tr == "glitch":
        chain += ",rgbashift=rh=-18:bh=18:enable='lt(t,0.22)',noise=alls=45:allf=t:enable='lt(t,0.22)'"
    chain += f",tpad=stop_mode=clone:stop_duration=1,trim=end_frame={F},format=yuv420p"
    k = nin; tail = []; last = "v0"; chain = f"{chain}[v0]" if n in SPLIT else f"[0:v]{chain}[v0]"
    if s.get("text") and n not in CARD and CAP.get(n) == "neon" and n not in PUNCH and n not in ENTRY:
        import fx
        nd = B / f"neon_{n:03d}"; col = CFG.get("neon", {}).get(str(n)) or ("cyan" if re.search(r"\d{4}|19|20", s["text"]) and n not in COUNT else "pink")
        fx.neon_caption(nd, caption_case(s["text"]), col, COUNT.get(n))
        inputs += ["-framerate", str(FPS), "-i", str(nd / "%03d.png")]
        chain += f";[{k}:v]format=rgba[ne];[{last}][ne]overlay=0:0:eof_action=repeat[v{k}]"; last = f"v{k}"; k += 1
    if n in NAME_CARD:
        inputs += ["-loop", "1", "-i", str(name_card_png(n, NAME_CARD[n]))]
        chain += f";[{k}:v]format=rgba,fade=in:st=0.1:d=0.35:alpha=1[nc];[{last}][nc]overlay=0:0:shortest=1[v{k}]"; last = f"v{k}"; k += 1
    if n in FREEZE and FREEZE[n].get("circle"):
        inputs += ["-loop", "1", "-i", str(circle_png(n, FREEZE[n]["circle"]))]; at = FREEZE[n]["at"]
        chain += f";[{k}:v]format=rgba,fade=in:st={at + 0.1:.3f}:d=0.2:alpha=1[ci];[{last}][ci]overlay=0:0:shortest=1[v{k}]"; last = f"v{k}"; k += 1
    if tr == "leak":
        import fx
        inputs += ["-i", str(fx.leak_clip())]
        chain += f";[{k}:v]tpad=stop_mode=add:stop_duration=30:color=black,format=gbrp[lk];[{last}]format=gbrp[bb];[bb][lk]blend=all_mode=screen:shortest=1,format=yuv420p[v{k}]"; last = f"v{k}"; k += 1
    chain += f";[{last}]null"
    run(*inputs, "-filter_complex", chain, "-frames:v", str(F), "-r", str(FPS), "-an",
        "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", str(out))
    if n in OVER:  # second pass, so a circle can follow the player on the finished picture
        import presets
        base = B / f"{n:03d}_base.mp4"; os.replace(out, base); presets.overlay(base, out, F, OVER[n], tuple(OVER[n].get("color") or CFG.get("color") or RED)); base.unlink()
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
