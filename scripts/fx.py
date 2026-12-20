#!/usr/bin/env python3
"""Effect segments rendered frame by frame with PIL and piped to ffmpeg (1920x1080, 30 fps, exact frame count).
Learned from a competitor (When Hockey Was Hockey) and used sparingly in our footage-first style:
  photo_card  printed photo with white border, drop shadow and slight tilt, over a blurred darkened copy;
              the card drifts and grows ~4%, the background moves less (depth)
  headline    navy card with a row of stadium lights, small yellow label, big white caps; words appear
              in sync with the voice (word times from transcript/words.json)
  paper       sentence on torn white paper strips over dark wood, key strip in red, strips drop in on their words
  dust_loop   film dust/scratch overlay (screen-blended over the finished video with grain and vignette)
Each function writes an mp4 that build.py then treats like a premade segment (captions/flash still apply)."""
import math, random, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

W, H, FPS = 1920, 1080, 30
FONTS = Path("images/fx/fonts")
FONT = str(FONTS / "Baskerville-Bold.ttf")          # text style 4: classic documentary serif
FONT_IT = str(FONTS / "Baskerville-BoldItalic.ttf")
GOLD, CREAM = (214, 170, 90), (245, 240, 230)


def ensure_fonts():
    """Save Baskerville Bold / Bold Italic out of the Mac's .ttc collection (ffmpeg drawtext cannot pick a face)."""
    if Path(FONT).exists() and Path(FONT_IT).exists(): return
    from fontTools.ttLib import TTCollection  # pip install fonttools
    FONTS.mkdir(parents=True, exist_ok=True)
    c = TTCollection("/System/Library/Fonts/Supplemental/Baskerville.ttc")
    c.fonts[1].save(FONT); c.fonts[3].save(FONT_IT)
FX = Path("images/fx")


def ease(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def back(x):  # ease-out with a small overshoot (pop)
    x = min(max(x, 0.0), 1.0); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


class Writer:
    def __init__(self, out, frames):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                   "-r", str(FPS), "-i", "-", "-frames:v", str(frames), "-c:v", "libx264", "-crf", "15",
                                   "-preset", "fast", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)

    def put(self, im):
        self.p.stdin.write(im.convert("RGB").tobytes())

    def close(self):
        self.p.stdin.close(); self.p.wait()
        if self.p.returncode: raise SystemExit("ffmpeg failed")


def cover(img, w, h):
    r = max(w / img.width, h / img.height)
    im = img.resize((math.ceil(img.width * r), math.ceil(img.height * r)), Image.LANCZOS)
    return im.crop(((im.width - w) // 2, (im.height - h) // 2, (im.width - w) // 2 + w, (im.height - h) // 2 + h))


# ---------------------------------------------------------------- photo card
def photo_card(img, out, frames, tilt=-1.5, drift=1, caption=False):
    """img: PIL image (the photo only). drift: +1 card moves right, -1 left. caption: leave room for a top-left caption."""
    img = img.convert("RGB")
    # background: same photo, cover, blurred, darkened, warm; 12% oversize for its own slow move
    bw, bh = int(W * 1.12), int(H * 1.12)
    bg = cover(img, bw, bh).filter(ImageFilter.GaussianBlur(45))
    bg = ImageEnhance.Brightness(ImageEnhance.Color(bg).enhance(0.7)).enhance(0.45)
    # card: photo fitted inside 76% of the height (or 78% width), white border, slight paper tint
    r = min(W * 0.70 / img.width, H * (0.66 if caption else 0.74) / img.height)
    ph = img.resize((int(img.width * r), int(img.height * r)), Image.LANCZOS)
    b = max(14, int(min(ph.size) * 0.035))
    card = Image.new("RGB", (ph.width + 2 * b, ph.height + 2 * b), (238, 234, 224)); card.paste(ph, (b, b))
    ImageDraw.Draw(card).rectangle((b - 1, b - 1, b + ph.width, b + ph.height), outline=(200, 196, 186), width=2)
    pad = 80
    big = Image.new("RGBA", (card.width + 2 * pad, card.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("L", big.size, 0); ImageDraw.Draw(sh).rectangle((pad + 10, pad + 22, pad + card.width + 10, pad + card.height + 22), fill=200)
    sh = sh.filter(ImageFilter.GaussianBlur(26))
    big.paste((0, 0, 0, 255), (0, 0), sh); big.paste(card, (pad, pad))
    big = big.rotate(tilt, resample=Image.BICUBIC, expand=True)
    wr = Writer(out, frames)
    for i in range(frames):
        t = i / max(frames - 1, 1); e = ease(t) * 0.6 + t * 0.4
        # background: slower move (depth)
        s = 1 + 0.03 * e; cw, ch = int(W * 1.12 / s), int(H * 1.12 / s)
        x0 = (bw - cw) // 2 - int(drift * 18 * e); y0 = (bh - ch) // 2
        frame = bg.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
        # card: grows 4%, drifts 30 px
        cs = 0.97 + 0.045 * e
        c = big.resize((int(big.width * cs), int(big.height * cs)), Image.BILINEAR)
        frame.paste(c, ((W - c.width) // 2 + int(drift * (30 * e - 15)), (H - c.height) // 2 - int(8 * e) + (70 if caption else 0)), c)
        wr.put(frame)
    wr.close()


# ---------------------------------------------------------------- headline card
def headline_bg():
    p = FX / "headline_bg.png"
    if p.exists(): return Image.open(p).convert("RGB")
    FX.mkdir(parents=True, exist_ok=True); rnd = random.Random(7)
    S = int(W * 1.08), int(H * 1.08)
    y = np.linspace(0, 1, S[1])[:, None]
    base = np.zeros((S[1], S[0], 3)); top, bot = np.array([16, 26, 46]), np.array([38, 54, 82])
    base[:] = (top + (bot - top) * y)[:, None, :]
    im = Image.fromarray(base.astype("uint8"))
    # faint crowd texture in the middle band
    n = (np.random.default_rng(3).random((S[1] // 4, S[0] // 4)) * 255).astype("uint8")
    crowd = Image.fromarray(n).resize(S).filter(ImageFilter.GaussianBlur(1.2))
    mask = Image.new("L", S, 0); ImageDraw.Draw(mask).rectangle((0, int(S[1] * .30), S[0], int(S[1] * .62)), fill=38)
    im = Image.composite(Image.merge("RGB", [crowd] * 3), im, mask.filter(ImageFilter.GaussianBlur(40)))
    # light beams from the top
    beams = Image.new("L", S, 0); d = ImageDraw.Draw(beams)
    for k in range(7):
        x = int(S[0] * (0.08 + k * 0.14)); dx = rnd.randint(-260, 260)
        d.polygon([(x - 18, 60), (x + 18, 60), (x + dx + 140, int(S[1] * .75)), (x + dx - 140, int(S[1] * .75))], fill=34)
    im = Image.composite(Image.new("RGB", S, (170, 190, 215)), im, beams.filter(ImageFilter.GaussianBlur(30)))
    # row of stadium lights (bokeh) across the top
    lights = Image.new("L", S, 0); d = ImageDraw.Draw(lights)
    for x in range(10, S[0], 26):
        for row in (22, 50):
            r = rnd.randint(7, 11); d.ellipse((x - r + (13 if row == 50 else 0), row - r, x + r + (13 if row == 50 else 0), row + r), fill=rnd.randint(170, 255))
    glow = lights.filter(ImageFilter.GaussianBlur(9)); lights = lights.filter(ImageFilter.GaussianBlur(2.5))
    im = Image.composite(Image.new("RGB", S, (255, 238, 205)), im, Image.eval(glow, lambda v: min(255, v * 2)))
    im = Image.composite(Image.new("RGB", S, (255, 250, 235)), im, lights)
    # darker floor
    fl = Image.new("L", S, 0); ImageDraw.Draw(fl).rectangle((0, int(S[1] * .62), S[0], S[1]), fill=70)
    im = Image.composite(Image.new("RGB", S, (10, 16, 30)), im, fl.filter(ImageFilter.GaussianBlur(50)))
    im.save(p); return im


def fit_font(lines, maxw, size, path=None):
    path = path or FONT
    while size > 60:
        f = ImageFont.truetype(path, size)
        if all(f.getlength(l) <= maxw for l in lines): return f
        size -= 6
    return ImageFont.truetype(path, size)


def classic_bg():
    """Dark warm card with a soft vignette (headline background for text style 4)."""
    p = FX / "classic_bg.png"
    if p.exists(): return Image.open(p).convert("RGB")
    FX.mkdir(parents=True, exist_ok=True); S = int(W * 1.08), int(H * 1.08)
    g = np.random.default_rng(2).normal(0, 4, (S[1], S[0], 1))
    im = Image.fromarray(np.clip(np.array([30, 26, 22]) + g, 0, 255).astype("uint8"))
    vig = Image.new("L", S, 0); ImageDraw.Draw(vig).ellipse((-S[0] * .15, -S[1] * .25, S[0] * 1.15, S[1] * 1.25), fill=255)
    im = Image.composite(im, ImageEnhance.Brightness(im).enhance(0.35), vig.filter(ImageFilter.GaussianBlur(200)))
    im.save(p); return im


def headline(out, frames, label, lines, word_times, t_shot):
    """lines: list of strings; word_times: start time (s, absolute) of each word in order."""
    bg = classic_bg(); bw, bh = bg.size
    f = fit_font(lines, W * 0.80, 230, FONT_IT); fl = ImageFont.truetype(FONT, 48)
    words = [(li, w) for li, l in enumerate(lines) for w in l.split()]
    # more card words than spoken words: pad at the front, so the last card word lands on the last spoken word
    word_times = list(word_times) or [t_shot]
    if len(word_times) < len(words): word_times = [word_times[0]] * (len(words) - len(word_times)) + word_times
    starts = [max(0.0, word_times[k] - t_shot - 0.04) for k in range(len(words))]
    asc = f.getmetrics()[0]; lh = int(f.size * 1.02); total_h = lh * len(lines); y0 = int(H * 0.47 - total_h / 2) + 20
    wr = Writer(out, frames)
    for i in range(frames):
        t = i / FPS; e = ease(i / max(frames - 1, 1))
        s = 1 + 0.04 * e; cw, ch = int(bw / s), int(bh / s)
        frame = bg.crop(((bw - cw) // 2, (bh - ch) // 2, (bw - cw) // 2 + cw, (bh - ch) // 2 + ch)).resize((W, H), Image.BILINEAR)
        txt = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(txt)
        a = int(255 * ease(t / 0.15))
        d.text((W / 2, y0 - 46), label, font=fl, fill=GOLD + (a,), anchor="ms")
        k = 0
        for li, l in enumerate(lines):
            ws = l.split(); x = W / 2 - f.getlength(l) / 2; y = y0 + li * lh
            for w in ws:
                p = (t - starts[k]) / 0.12
                if p > 0:
                    al = int(255 * ease(p)); dy = int(18 * (1 - ease(p)))
                    d.text((x + 6, y + asc + 8 + dy), w, font=f, fill=(0, 0, 0, int(al * 0.55)), anchor="ls")
                    d.text((x, y + asc + dy), w, font=f, fill=CREAM + (al,), anchor="ls")  # baseline, so words line up
                x += f.getlength(w + " "); k += 1
        frame.paste(txt, (0, 0), txt); wr.put(frame)
    wr.close()


# ---------------------------------------------------------------- paper strips
def wood_bg():
    p = FX / "wood_bg.png"
    if p.exists(): return Image.open(p).convert("RGB")
    FX.mkdir(parents=True, exist_ok=True); g = np.random.default_rng(11)
    S = int(W * 1.08), int(H * 1.08)
    n = g.random((S[1] // 3, 60)); im = Image.fromarray((n * 255).astype("uint8")).resize(S, Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))
    a = np.asarray(im).astype(float) / 255
    yy = np.arange(S[1])[:, None]; grain = 0.5 + 0.5 * np.sin(yy / 9.0 + a * 6)
    planks = ((yy // 150) % 2) * 0.06; seams = (yy % 150 < 3) * 0.5
    v = np.clip(0.55 * a + 0.45 * grain - planks - seams, 0, 1)
    rgb = np.stack([60 + 70 * v, 38 + 45 * v, 24 + 28 * v], -1)
    im = Image.fromarray(rgb.astype("uint8"))
    vig = Image.new("L", S, 0); ImageDraw.Draw(vig).ellipse((-S[0] * .2, -S[1] * .3, S[0] * 1.2, S[1] * 1.3), fill=255)
    im = Image.composite(im, ImageEnhance.Brightness(im).enhance(0.4), vig.filter(ImageFilter.GaussianBlur(160)))
    im.save(p); return im


def paper_strip(text, font, color, seed):
    rnd = random.Random(seed)
    tw = int(font.getlength(text)); w, h = tw + 120, int(font.size * 1.25)
    m = Image.new("L", (w, h + 20), 0); d = ImageDraw.Draw(m)
    top = [(x, 10 + rnd.randint(-5, 5)) for x in range(0, w + 1, 14)]
    bot = [(x, h + 10 + rnd.randint(-5, 5)) for x in range(w, -1, -14)]
    d.polygon([(4 + rnd.randint(0, 6), 10)] + top + [(w - 4 - rnd.randint(0, 6), h + 10)] + bot, fill=255)
    paper = np.full((h + 20, w, 3), 236, float); paper += np.random.default_rng(seed).normal(0, 6, paper.shape)
    pim = Image.fromarray(np.clip(paper, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8))
    ImageDraw.Draw(pim).text((w / 2, (h + 20) / 2 + 4), text, font=font, fill=color, anchor="mm")
    strip = Image.new("RGBA", (w + 60, h + 80), (0, 0, 0, 0))
    sh = Image.new("L", strip.size, 0); sh.paste(Image.eval(m, lambda v: v * 0.7), (36, 44)); sh = sh.filter(ImageFilter.GaussianBlur(10))
    strip.paste((0, 0, 0, 255), (0, 0), sh); strip.paste(pim, (30, 30), m)
    return strip.rotate(rnd.uniform(-1.6, 1.6), resample=Image.BICUBIC, expand=True)


def paper(out, frames, label, strips, red, strip_times, t_shot):
    """strips: list of strings; red: indexes printed in red; strip_times: absolute start of each strip's first word."""
    bg = wood_bg(); bw, bh = bg.size
    f = fit_font(strips, W * 0.62, 120); fl = ImageFont.truetype(FONT, 48)
    imgs = [paper_strip(s, f, (178, 28, 36) if k in red else (28, 28, 30), 40 + k) for k, s in enumerate(strips)]
    gap = int(f.size * 1.32); y0 = int(H * 0.52 - gap * len(strips) / 2)
    offs = [(-40, 0), (30, 0), (-10, 0), (20, 0)]
    starts = [max(0.0, strip_times[k] - t_shot - 0.05) for k in range(len(strips))]
    wr = Writer(out, frames)
    for i in range(frames):
        t = i / FPS; e = ease(i / max(frames - 1, 1))
        s = 1 + 0.035 * e; cw, ch = int(bw / s), int(bh / s)
        frame = bg.crop(((bw - cw) // 2, (bh - ch) // 2, (bw - cw) // 2 + cw, (bh - ch) // 2 + ch)).resize((W, H), Image.BILINEAR)
        d = ImageDraw.Draw(frame)
        d.text((W / 2, y0 - 40), label, font=fl, fill=(236, 232, 222), anchor="ms")
        for k, im in enumerate(imgs):
            p = (t - starts[k]) / 0.16
            if p <= 0: continue
            sc = 1.25 - 0.25 * back(p); al = ease(p * 1.6)
            c = im.resize((int(im.width * sc), int(im.height * sc)), Image.BILINEAR)
            if al < 1:
                a = c.getchannel("A").point(lambda v: int(v * al)); c.putalpha(a)
            x = (W - c.width) // 2 + offs[k % 4][0]; y = y0 + k * gap - (c.height - im.height) // 2 - im.height // 2 + gap // 2
            frame.paste(c, (x, y), c)
        wr.put(frame)
    wr.close()


# ---------------------------------------------------------------- film dust overlay
def dust_loop(frames=150):
    p = FX / "dust.mp4"
    if p.exists(): return p
    FX.mkdir(parents=True, exist_ok=True); rnd = random.Random(5)
    wr = Writer(p, frames)
    hairs = []
    for i in range(frames):
        im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im)
        for _ in range(rnd.randint(2, 7)):  # specks, one frame each
            x, y, r = rnd.randint(0, W), rnd.randint(0, H), rnd.uniform(1.2, 3.2)
            d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.randint(120, 230))
        if rnd.random() < 0.05: hairs.append([rnd.randint(0, W), rnd.randint(0, H), rnd.randint(3, 6), rnd.random() * 6.28])
        for h in hairs:  # a few hairs that last a few frames
            x, y, _, a = h; pts = [(x + 6 * k * math.cos(a + k * 0.3), y + 6 * k * math.sin(a + k * 0.3)) for k in range(9)]
            d.line(pts, fill=150, width=2); h[2] -= 1
        hairs[:] = [h for h in hairs if h[2] > 0]
        if rnd.random() < 0.08:  # faint vertical scratch
            x = rnd.randint(0, W); d.line((x, 0, x + rnd.randint(-8, 8), H), fill=70, width=1)
        wr.put(Image.merge("RGB", [im.filter(ImageFilter.GaussianBlur(0.6))] * 3))
    wr.close(); return p
