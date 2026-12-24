"""Evidence cards and overlays (built 2026-12-23 after studying a Whalers documentary; our own design).
Full-screen cards, plan key  "card": {"type": ..., ...}      Overlays on footage, plan key  "over": {"type": ..., ...}
  led     {"num": "3,300", "label": "PENALTY MINUTES", "top": "...", "foot": "..."}     penalty-clock number, counts up
  score   {"home": ["DETROIT", 5], "away": ["CHICAGO", 3], "top": "...", "foot": "..."}
  ticket  {"date": "April 13, 1997", "day": "SUNDAY", "place": "Joe Louis Arena"}
  quote   {"text": "...", "by": "Bob Probert"}                 words light up on the voice; a pick (if any) plays beside it
  facts   {"kicker": "THE COACH", "name": "...", "lines": ["...", "..."], "side": "left|right"}   needs a pick (photo or clip)
  news    {"box": [[x0,y0,x1,y1], ...], "source": "...", "date": "...", "at": 0.8}     needs a pick (scan); marker swipes each box
  ledger  {"title": "...", "rows": [["Fine", "$10,000"], ...]}                         money or sums typed on paper, with bars
  table   {"kicker": "...", "title": "...", "rows": [["Games", "935"], ...], "hi": 2}  up to 5 rows, one highlighted
Overlays: led {"num", "label"}, ticket {"date", "day", "place"}, circle {"at": s, "xy": [x, y], "r": 0.16, "name": "...", "sub": "NO. 24"}
  the circle follows the player (optical flow) from "at" on. "color": [r, g, b] on any of them, else the plan's "color" (team colour)."""
import math, re, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import fx
from fx import W, H, FPS, ease, back, Writer, cover

SUP = "/System/Library/Fonts/Supplemental/"
DIN, TYPE = SUP + "DIN Condensed Bold.ttf", SUP + "Courier New Bold.ttf"
CREAM, GOLD, PAPER, INK = (245, 240, 230), (214, 170, 90), (236, 228, 208), (30, 28, 30)
LAMP, WHITE = (255, 74, 38), (255, 236, 214)     # goal-lamp red digits, warm white labels
MIN = {"led": 1.8, "score": 2.2, "ticket": 1.7, "quote": 2.0, "facts": 2.2, "news": 2.2, "ledger": 2.8, "table": 3.0}  # seconds to read


def F(path, size): return ImageFont.truetype(str(path), int(size))


def fit(path, texts, maxw, size, low=26):
    while size > low and max(F(path, size).getlength(t) for t in texts) > maxw: size -= 2
    return F(path, size)


def wrap(text, font, maxw):
    out, cur = [], ""
    for w in text.split():
        if cur and font.getlength(cur + " " + w) > maxw: out.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    return out + [cur]


def balanced(text, font, maxw):
    n = len(wrap(text, font, maxw)); w = maxw
    while w > 300 and len(wrap(text, font, w - 20)) == n: w -= 20
    return wrap(text, font, w)


def lift(c, k=0.45): return tuple(int(v + (255 - v) * k) for v in c)   # lighter version of a dark team colour


def readable(c):  # team colour light enough to be read on the dark background
    c = tuple(c)
    while 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] < 105: c = lift(c, 0.12)
    return c


_bg = {}


def scene(color):
    """Dark ice: charcoal with a team-colour glow and faint rink lines (8% oversize for the slow push)."""
    color = tuple(color)
    if color in _bg: return _bg[color]
    w, h = int(W * 1.08), int(H * 1.08); yy, xx = np.mgrid[0:h, 0:w].astype(float)
    g = np.exp(-(((xx - w * .2) / (w * .5)) ** 2 + ((yy - h * .3) / (h * .6)) ** 2))[..., None]
    g2 = np.exp(-(((xx - w) / (w * .35)) ** 2 + ((yy - h) / (h * .5)) ** 2))[..., None]
    a = np.array([15, 16, 20]) + np.array(lift(color, .1)) * (0.34 * g + 0.2 * g2) + np.random.default_rng(4).normal(0, 1.6, (h, w, 1))
    im = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m); cx, cy, r = int(w * .8), int(h * .62), int(h * .52)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=22, width=7); d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=22); d.line((cx, 0, cx, h), fill=18, width=9)
    im.paste((255, 255, 255), (0, 0), m.filter(ImageFilter.GaussianBlur(1.5))); _bg[color] = im; return im


def push(bg, k, z=0.04):
    s = 1 + z * k; cw, ch = bg.width / s, bg.height / s
    return bg.resize((W, H), Image.BILINEAR, box=((bg.width - cw) / 2, (bg.height - ch) / 2, (bg.width + cw) / 2, (bg.height + ch) / 2))


def stage(out, frames, color, paint):
    bg = scene(color); wr = Writer(out, frames)
    for i in range(frames):
        fr = push(bg, i / max(1, frames - 1)); wr.put(paint(fr, i / FPS) or fr)
    wr.close()


def say(fr, xy, text, font, color, a=1.0, anchor="la"):
    """Text at opacity a (0-1)."""
    if a <= 0 or not text: return
    l, t, r, b = font.getbbox(text, anchor=anchor); m = Image.new("L", (int(r - l) + 8, int(b - t) + 8), 0)
    ImageDraw.Draw(m).text((4 - l, 4 - t), text, font=font, fill=int(255 * min(1, a)), anchor=anchor); fr.paste(tuple(color[:3]), (int(xy[0] + l - 4), int(xy[1] + t - 4)), m)


def slash(d, x, y, color, p=1.0, n=1):
    """Our accent: two leaning bars, team colour then cream (grows with p)."""
    a = int(120 * p) * n
    if a > 4: d.polygon([(x + 8, y), (x + a, y), (x + a - 8, y + 9), (x, y + 9)], fill=readable(color)); d.polygon([(x + a + 14, y), (x + a + 44, y), (x + a + 36, y + 9), (x + a + 6, y + 9)], fill=CREAM)


def shade(im, blur=22, off=(8, 18), a=190, pad=60):
    """Layer with a soft drop shadow around an RGBA/RGB picture."""
    im = im.convert("RGBA"); c = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0)); s = Image.new("L", c.size, 0)
    s.paste(im.getchannel("A").point(lambda v: v * a // 255), (pad + off[0], pad + off[1])); s = s.filter(ImageFilter.GaussianBlur(blur))
    c.putalpha(s); c.alpha_composite(im, (pad, pad)); return c


def fade(layer, p):
    if p >= 1: return layer
    layer = layer.copy(); layer.putalpha(layer.getchannel("A").point(lambda v: int(v * max(0, p)))); return layer


def counted(text, p):
    """'$147.5 MILLION' at progress p: the first number runs up from 0, everything else stays."""
    m = re.search(r"\d[\d,]*(\.\d+)?", text)
    if not m or p >= 1 or re.fullmatch(r"(18|19|20)\d\d", m[0]) or ":" in text: return text
    dec = len(m[1]) - 1 if m[1] else 0; v = float(m[0].replace(",", "")) * (1 - (1 - max(0, p)) ** 3)
    return text[:m.start()] + (f"{v:,.{dec}f}" if "," in m[0] or dec else f"{v:.0f}") + text[m.end():]


# ---------------------------------------------------------------- dot-matrix board
def dots(items, gw, gh, cell):
    """items: [(text, size in dots, x, y, colour, anchor)] on a gw x gh dot grid -> lit RGB picture with glow."""
    lit = np.zeros((gh, gw, 3))
    for text, size, x, y, col, anchor in items:
        big = Image.new("L", (gw * 4, gh * 4), 0); ImageDraw.Draw(big).text((x * 4, y * 4), text, font=F(DIN, size * 4), fill=255, anchor=anchor)
        m = np.asarray(big.resize((gw, gh), Image.BOX)).astype(float) / 255
        lit = np.maximum(lit, (m > 0.42)[..., None] * np.array(col, float))
    yy, xx = np.mgrid[0:cell, 0:cell]; c = (cell - 1) / 2; k = np.clip((cell * 0.43 - np.hypot(xx - c, yy - c)) + 0.5, 0, 1)[None, :, None, :, None]
    base = np.where(lit.sum(-1, keepdims=True) > 0, lit, np.array([25, 15, 13.0]))
    a = (base[:, None, :, None, :] * k).reshape(gh * cell, gw * cell, 3)
    sharp = Image.fromarray(a.astype("uint8")); l = Image.fromarray(lit.astype("uint8")).resize(sharp.size, Image.BILINEAR)
    glow = np.asarray(l.filter(ImageFilter.GaussianBlur(cell * 1.6))).astype(float) * 0.42
    return Image.fromarray(np.clip(np.asarray(sharp).astype(float) + glow + 5, 0, 255).astype("uint8"))


def board(pic, rim=12):
    """Metal frame around a dot picture."""
    w, h = pic.width + 2 * rim + 20, pic.height + 2 * rim + 20; b = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=(58, 60, 66)); d.rounded_rectangle((3, 3, w - 4, h - 4), 14, fill=(30, 31, 35)); d.rounded_rectangle((rim, rim, w - rim - 1, h - rim - 1), 6, fill=(7, 6, 7))
    b.paste(pic, (rim + 10, rim + 10)); return b


def dot_size(text, gw, size):
    while size > 9 and F(DIN, size * 4).getlength(text) / 4 > gw: size -= 1
    return size


def led(out, frames, c, color, **_):
    gw, gh, cell = 150, 56, 10; num, label = str(c["num"]), str(c.get("label", "")).upper(); at = c.get("at", 0.2)
    s = dot_size(num.upper(), gw - 12, 46 if label else 58); ls = dot_size(label, gw - 12, 14); cache = {}
    def paint(fr, t):
        p = (t - at) / 0.8; txt = counted(num.upper(), p) if p > 0 else ""; lab = label if t > at + 0.55 else ""
        if (txt, lab) not in cache:
            cache.clear(); cache[txt, lab] = board(dots([(txt, s, gw // 2, (gh - (17 if label else 0)) // 2 + s // 10, LAMP, "mm")] + ([(lab, ls, gw // 2, gh - 6, WHITE, "mm")] if lab else []), gw, gh, cell))
        b = cache[txt, lab]; x, y = (W - b.width) // 2, (H - b.height) // 2; fr.paste(b, (x, y), b); d = ImageDraw.Draw(fr)
        if c.get("top"): d.text((x + 6, y - 24), c["top"].upper(), font=F(DIN, 50), fill=GOLD, anchor="ls")
        if c.get("foot") and t > at + 0.7:
            slash(d, x + 6, y + b.height + 30, color, ease((t - at - 0.7) / 0.3)); d.text((x + 6, y + b.height + 60), c["foot"], font=fit(fx.FONT, [c["foot"]], 1440, 48), fill=CREAM)
    stage(out, frames, color, paint)


def score(out, frames, c, color, **_):
    gw, gh, cell = 150, 66, 10; at = c.get("at", 0.2); (hn, hs), (an, as_) = c["home"], c["away"]
    ns = min(dot_size(hn.upper(), 66, 17), dot_size(an.upper(), 66, 17)); cache = {}
    def paint(fr, t):
        k = (t > at, t > at + 0.35, t > at + 0.8)
        if k not in cache:
            it = [(hn.upper(), ns, 38, 12, WHITE, "mm"), (an.upper(), ns, 112, 12, WHITE, "mm")] if k[0] else []
            if k[1]: it.append((str(hs), 44, 38, 44, LAMP, "mm"))
            if k[2]: it += [(str(as_), 44, 112, 44, LAMP, "mm"), (c.get("mid", "FINAL"), 11, 75, 42, WHITE, "mm")]
            cache[k] = board(dots(it, gw, gh, cell))
        b = cache[k]; x, y = (W - b.width) // 2, (H - b.height) // 2; fr.paste(b, (x, y), b); d = ImageDraw.Draw(fr)
        if c.get("top"): d.text((W / 2, y - 26), c["top"].upper(), font=F(DIN, 52), fill=GOLD, anchor="ms")
        if c.get("foot") and t > at + 1.0: d.text((W / 2, y + b.height + 74), c["foot"], font=fit(fx.FONT, [c["foot"]], 1440, 50), fill=CREAM, anchor="ms")
    stage(out, frames, color, paint)


# ---------------------------------------------------------------- arena ticket (dates)
def ticket_art(c, color, t):
    """Ticket at time t: coloured stub with a bar code on the left, date wiped on, place typed."""
    w, h, stub = 1240, 440, 250; k = tuple(int(v * 0.92) for v in color); im = Image.new("RGB", (w, h), PAPER)
    g = np.random.default_rng(6).normal(0, 4, (h, w, 1)); im = Image.fromarray(np.clip(np.asarray(im) + g, 0, 255).astype("uint8")); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, stub, h), fill=k); rnd = np.random.default_rng(12); y = 40
    while y < h - 44: b = int(rnd.integers(3, 12)); d.rectangle((34, y, 104, min(y + b, h - 40)), fill=PAPER); y += b + int(rnd.integers(4, 9))
    v = Image.new("L", (h, 110), 0); vd = ImageDraw.Draw(v); vd.text((h / 2, 34), "PENALTY BOX", font=F(DIN, 60), fill=255, anchor="mm"); vd.text((h / 2, 88), "ADMIT ONE", font=F(DIN, 38), fill=200, anchor="mm")
    v = v.rotate(90, expand=True); im.paste(PAPER, (122, 0), v)
    for y in range(18, h, 22): d.line((stub + 14, y, stub + 14, y + 10), fill=(150, 140, 120), width=3)
    x = stub + 62; d.text((x, 52), str(c.get("day") or "GAME DAY").upper(), font=F(DIN, 56), fill=k if sum(k) < 520 else INK)
    d.rectangle((x, 122, w - 60, 126), fill=(170, 158, 132))
    f = fit(fx.FONT, [c["date"]], w - x - 60, 140); p = ease((t - 0.28) / 0.4)
    if p > 0:
        l = Image.new("L", (w, h), 0); ImageDraw.Draw(l).text((x, 292), c["date"], font=f, fill=255, anchor="ls"); l.paste(0, (int(x + (f.getlength(c["date"]) + 20) * p), 0, w, h)); im.paste(INK, (0, 0), l)
    pl = str(c.get("place", "")); n = int(len(pl) * min(1, max(0, (t - 0.65) / 0.5))); d.text((x, 340), pl[:n] + ("_" if 0 < n < len(pl) else ""), font=fit(TYPE, [pl or "x"], w - x - 60, 56), fill=(70, 62, 56))
    m = Image.new("L", (w, h), 255); md = ImageDraw.Draw(m)
    for yy in (0, h): md.ellipse((stub + 14 - 24, yy - 24, stub + 14 + 24, yy + 24), fill=0)
    for yy in range(22, h, 44): md.ellipse((w - 9, yy - 9, w + 9, yy + 9), fill=0)
    im.putalpha(m); return im


def ticket(out, frames, c, color, **_):
    keep = {}
    def paint(fr, t):
        k = min(t, 1.3)
        if k not in keep: keep.clear(); keep[k] = shade(ticket_art(c, color, k)).rotate(-3.2, Image.BICUBIC, expand=True)
        b = keep[k]; s = (1.16 - 0.16 * ease(t / 0.22)) * (1.02 + 0.03 * t / (frames / FPS)); b = b.resize((int(b.width * s), int(b.height * s)), Image.BILINEAR)
        b = fade(b, t / 0.14); fr.paste(b, ((W - b.width) // 2, (H - b.height) // 2), b)
    stage(out, frames, color, paint)


# ---------------------------------------------------------------- framed picture beside text
class Print:
    """Photo or moving footage as a bordered print. frames: list of PIL images (1 = still)."""
    def __init__(s, frames, maxw, maxh, tilt):
        f0 = frames[0]; r = min(maxw / f0.width, maxh / f0.height); s.size = (int(f0.width * r), int(f0.height * r)); s.frames, s.tilt, s.last = frames, tilt, None

    def at(s, i):
        j = min(i, len(s.frames) - 1)
        if s.last and s.last[0] == j: return s.last[1]
        ph = s.frames[j].convert("RGB").resize(s.size, Image.LANCZOS if len(s.frames) == 1 else Image.BILINEAR); c = Image.new("RGB", (ph.width + 28, ph.height + 28), CREAM); c.paste(ph, (14, 14))
        s.last = (j, shade(c).rotate(s.tilt, Image.BICUBIC, expand=True)); return s.last[1]


def spoken(tokens, words, t0):
    """Second (inside the shot) at which each card word is said: best alignment with the spoken words, else spread evenly."""
    n = lambda s: re.sub(r"[^a-z0-9]", "", s.lower()); a = [n(x) for x in tokens]; b = [n(w["word"]) for w in words]
    best = max(range(-len(a) + 1, len(b)), key=lambda o: sum(0 <= i + o < len(b) and a[i] == b[i + o] for i in range(len(a))), default=0) if b else 0
    hit = sum(0 <= i + best < len(b) and a[i] == b[i + best] for i in range(len(a)))
    if hit < 0.5 * len(a): e = (words[-1]["start"] - t0) if words else 1.5; return [0.15 + max(0.3, e - 0.15) * i / max(1, len(a) - 1) for i in range(len(a))]
    return [max(0.05, words[min(max(i + best, 0), len(b) - 1)]["start"] - t0 - 0.05) for i in range(len(a))]


def quote(out, frames, c, color, media=None, words=(), t0=0.0):
    x, tw = 170, (900 if media else 1520); size = 104
    while size > 50 and len(wrap(c["text"], F(fx.FONT_IT, size), tw)) * size * 1.22 > 560: size -= 4
    f = F(fx.FONT_IT, size); lines = balanced(c["text"], f, tw); at = spoken(c["text"].split(), list(words), t0); lh = int(size * 1.22); y0 = (H - lh * len(lines)) // 2 - 10
    pr = Print(media, W * 0.36, H * 0.66, 2) if media else None
    def paint(fr, t):
        d = ImageDraw.Draw(fr); say(fr, (x - 10, y0 + 108), "\u201c", F(fx.FONT, 330), readable(color), ease(t / 0.2), "ls")
        k = 0
        for li, l in enumerate(lines):
            xx = x
            for w in l.split():
                p = ease((t - at[k]) / 0.14); say(fr, (xx, y0 + li * lh), w, f, CREAM, 0.3 + 0.7 * p); xx += f.getlength(w + " "); k += 1
        y = y0 + lh * len(lines) + 34; slash(d, x, y, color, ease((t - 0.2) / 0.3)); say(fr, (x, y + 30), c.get("by", "").upper(), F(DIN, 56), GOLD, ease((t - 0.3) / 0.2))
        if pr: b = pr.at(int(t * FPS)); e = ease(t / 0.4); fr.paste(b, (int(W * 0.79 - b.width / 2 + (1 - e) * 300), (H - b.height) // 2), b)
    stage(out, frames, color, paint)


def facts(out, frames, c, color, media=None, **_):
    left = c.get("side", "left") == "left"; f0 = media[0]; wide = f0.width / f0.height > 1.15
    pr = Print(media, W * (0.52 if wide else 0.40), H * 0.72, -1.8 if left else 1.8); pw = pr.size[0] + 40; m = 130
    px = m + pw / 2 if left else W - m - pw / 2; tx = m + pw + 90 if left else m; tw = W - pw - 2 * m - 90
    fn = fit(fx.FONT, max((wrap(c["name"], F(fx.FONT, 104), tw), [c["name"]]), key=len), tw, 104); name = wrap(c["name"], fn, tw + 4)
    fl = F(fx.FONT, 46); lines = [wrap(l, fl, tw - 40) for l in c.get("lines", [])]; T = frames / FPS
    at = c.get("at") or [min(0.7 + k * 0.7, T * 0.45 + k * 0.4) for k in range(len(lines))]
    hh = 70 + len(name) * fn.size * 1.1 + 40 + sum(len(l) * 60 + 24 for l in lines); y0 = (H - hh) / 2
    def paint(fr, t):
        b = pr.at(int(t * FPS)); e = ease(t / 0.35); s = 1 + 0.025 * t / T; b = b.resize((int(b.width * s), int(b.height * s)), Image.BILINEAR)
        fr.paste(b, (int(px - b.width / 2 + (1 - e) * (-260 if left else 260)), (H - b.height) // 2), b); d = ImageDraw.Draw(fr, "RGBA"); y = y0
        say(fr, (tx, y), c.get("kicker", "").upper(), F(DIN, 54), GOLD, ease((t - 0.15) / 0.2)); y += 66
        for l in name: p = ease((t - 0.2) / 0.25); say(fr, (tx - 30 * (1 - p), y), l, fn, CREAM, p); y += fn.size * 1.1
        slash(d, tx, y + 14, color, ease((t - 0.35) / 0.3)); y += 52
        for ls, a in zip(lines, at):
            p = ease((t - a) / 0.25); al = int(255 * p)
            if al: d.polygon([(tx + 6, y + 12), (tx + 16, y + 12), (tx + 10, y + 44), (tx, y + 44)], fill=readable(color) + (al,))
            for l in ls: say(fr, (tx + 40 + 16 * (1 - p), y), l, fl, CREAM, p); y += 60
            y += 24
    stage(out, frames, color, paint)


# ---------------------------------------------------------------- newspaper with a moving marker
def news(out, frames, c, color, media=None, **_):
    im = media[0].convert("RGB"); bx = c.get("box") or []; T = frames / FPS; at = c.get("at", 0.7); mark = tuple(c.get("marker", (255, 226, 60)))
    iw, ih = im.size
    if bx and (max(b[2] for b in bx) - min(b[0] for b in bx)) * iw * 1.06 > ih * W / H:
        cw = int(iw * 1.08); ch = int(cw * H / W); back_ = cover(im, cw, ch).filter(ImageFilter.GaussianBlur(cw / 60)).point(lambda v: int(v * 0.28)).convert("RGBA")
        l = shade(im, max(6, cw // 110), (0, cw // 160), 230, cw // 40); px, py = (cw - iw) // 2, int((ch - ih) * 0.38); q = Image.new("RGBA", back_.size, (0, 0, 0, 0)); q.paste(l, (px - cw // 40, py - cw // 40)); back_.alpha_composite(q)
        im = back_.convert("RGB"); bx = [[(b[0] * iw + px) / cw, (b[1] * ih + py) / ch, (b[2] * iw + px) / cw, (b[3] * ih + py) / ch] for b in bx]
    x0, y0, x1, y1 = (min(b[0] for b in bx), min(b[1] for b in bx), max(b[2] for b in bx), max(b[3] for b in bx)) if bx else (0.2, 0.2, 0.8, 0.6)
    iw, ih = im.size; cx, cy = (x0 + x1) / 2 * iw, (y0 + y1) / 2 * ih
    w1 = max((x1 - x0) * iw * 1.25, (y1 - y0) * ih * 1.5 * W / H); w1 = min(max(w1, W / 2.2), iw, ih * W / H) if min(iw, ih * W / H) > W / 2.2 else min(iw, ih * W / H); w0 = min(w1 * 1.35, iw, ih * W / H)
    wr = Writer(out, frames); from PIL import ImageChops
    per = min(0.6, (T - at - 0.3) / max(1, len(bx)))
    for i in range(frames):
        t = i / FPS; e = ease(min(1, t / max(0.5, T * 0.8))); w = w0 + (w1 - w0) * e; h = w * H / W
        X = min(max(cx - w / 2, 0), iw - w); Y = min(max(cy - h / 2, 0), ih - h); fr = im.resize((W, H), Image.LANCZOS, box=(X, Y, X + w, Y + h)); s = W / w
        lay = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(lay)
        for k, b in enumerate(bx):
            p = ease((t - at - k * per) / max(0.15, per * 0.9))
            if p > 0:
                l, tp, r, bt = (b[0] * iw - X) * s, (b[1] * ih - Y) * s, (b[2] * iw - X) * s, (b[3] * ih - Y) * s; r = l + (r - l) * p
                d.polygon([(l - 10, tp + 3), (r + 12, tp - 3), (r + 4, bt + 2), (l - 4, bt + 5)], fill=mark)
        fr = ImageChops.multiply(fr, lay.filter(ImageFilter.GaussianBlur(1.2)))
        if c.get("source"):
            g = np.zeros((H, W), "uint8"); g[H - 260:] = np.linspace(0, 225, 260).astype("uint8")[:, None]; fr.paste((8, 8, 10), (0, 0), Image.fromarray(g)); d = ImageDraw.Draw(fr)
            slash(d, 110, H - 142, color); d.text((110, H - 118), c["source"].upper(), font=F(DIN, 58), fill=CREAM); d.text((124 + F(DIN, 58).getlength(c["source"].upper()), H - 112), c.get("date", "").upper(), font=F(DIN, 48), fill=GOLD)
        wr.put(fr)
    wr.close()


# ---------------------------------------------------------------- ledger and table
def value(s): m = re.search(r"\d[\d,]*(\.\d+)?", s); k = s.lower(); return float(m[0].replace(",", "")) * (1e6 if "million" in k else 1e3 if "thousand" in k else 1) if m else 0


def steps(c, rows, T): return c.get("at") if isinstance(c.get("at"), list) else [0.35 + k * min(0.75, (T * 0.6) / max(1, len(rows))) for k in range(len(rows))]


def ledger(out, frames, c, color, **_):
    rows = c["rows"]; T = frames / FPS; at = steps(c, rows, T); w, h = 1500, 230 + 170 * len(rows); top = max(value(r[1]) for r in rows) or 1; k = tuple(color) if sum(color) < 420 else (150, 30, 34)
    base = Image.fromarray(np.clip(np.array(PAPER) + np.random.default_rng(9).normal(0, 4, (h, w, 1)), 0, 255).astype("uint8")); d = ImageDraw.Draw(base)
    for y in range(170, h, 56): d.line((0, y, w, y), fill=(206, 200, 186), width=2)
    d.line((118, 0, 118, h), fill=(206, 120, 112), width=3)
    for y in range(80, h, 170): d.ellipse((38, y - 17, 72, y + 17), fill=(32, 32, 36))
    ft = fit(TYPE, [c["title"].upper()], w - 230, 64); d.text((160, 56), c["title"].upper(), font=ft, fill=INK); d.line((160, 140, w - 80, 140), fill=INK, width=4)
    fv = fit(DIN, [r[1] for r in rows], 520, 104); fl = fit(TYPE, [r[0] for r in rows], w - 330 - max(fv.getlength(r[1]) for r in rows), 54)
    def paint(fr, t):
        p = base.copy(); d = ImageDraw.Draw(p)
        for i, (r, a) in enumerate(zip(rows, at)):
            if t < a: continue
            y = 180 + 170 * i; n = int(len(r[0]) * min(1, (t - a) / 0.35)); d.text((160, y + 24), r[0][:n] + ("_" if n < len(r[0]) else ""), font=fl, fill=INK); q = min(1, (t - a) / 0.7)
            col = k if i == c.get("hi", len(rows) - 1) else (60, 62, 70); d.text((w - 80, y + 96), counted(r[1], q), font=fv, fill=col, anchor="rs"); bw = (w - 240) * value(r[1]) / top * ease(q); d.rectangle((160, y + 112, 160 + max(6, bw), y + 126), fill=col)
        b = shade(p).rotate(1.1, Image.BICUBIC, expand=True); s = min(1, 940 / b.height) * (1 + 0.025 * t / T); b = b.resize((int(b.width * s), int(b.height * s)), Image.BILINEAR); fr.paste(fade(b, t / 0.12), ((W - b.width) // 2, (H - b.height) // 2), fade(b, t / 0.12))
    stage(out, frames, color, paint)


def table(out, frames, c, color, **_):
    rows = c["rows"][:5]; T = frames / FPS; at = steps(c, rows, T); x, w, rh = 230, 1460, 118; y0 = (H - (210 + rh * len(rows))) // 2; ft = fit(fx.FONT, [c["title"]], w, 104); fk = fit(fx.FONT, [r[0] for r in rows], w * 0.6, 56); fv = fit(DIN, [r[1] for r in rows], w * 0.42, 92)
    def paint(fr, t):
        d = ImageDraw.Draw(fr, "RGBA"); d.text((x, y0 - 56), c.get("kicker", "").upper(), font=F(DIN, 52), fill=GOLD); d.text((x, y0), c["title"], font=ft, fill=CREAM); slash(d, x, y0 + 136, color, ease(t / 0.3))
        for i, (r, a) in enumerate(zip(rows, at)):
            p = ease((t - a) / 0.22); y = y0 + 200 + i * rh
            if p <= 0: continue
            hi = i == c.get("hi"); al = int(255 * p)
            if hi: d.polygon([(x - 26, y), (x + w + 34, y), (x + w + 20, y + rh - 10), (x - 40, y + rh - 10)], fill=tuple(color) + (al,))
            else: d.line((x, y + rh - 6, x + w, y + rh - 6), fill=(255, 255, 255, int(46 * p)), width=2)
            say(fr, (x + 24 * (1 - p), y + rh / 2 - 6), r[0], fk, CREAM, p, "lm"); say(fr, (x + w, y + rh / 2 + 6), counted(r[1], (t - a) / 0.5), fv, CREAM if hi else WHITE, p, "rm")
    stage(out, frames, color, paint)


CARDS = {"led": led, "score": score, "ticket": ticket, "quote": quote, "facts": facts, "news": news, "ledger": ledger, "table": table}


# ---------------------------------------------------------------- overlays on footage
def over_led(c, color, frames):
    num = str(c["num"]).upper(); cell = 7; size = 19; gw = int(F(DIN, size * 4).getlength(num) / 4) + 12; at = c.get("at", 0.25); cache = {}
    while gw * cell > 1500: size -= 1; gw = int(F(DIN, size * 4).getlength(num) / 4) + 12
    def paint(fr, i):
        t = i / FPS - at
        if t < 0: return
        txt = counted(num, t / 0.7)
        if txt not in cache: cache.clear(); cache[txt] = shade(board(dots([(txt, size, gw // 2, 12, LAMP, "mm")], gw, 22, cell), 8), 14, (4, 8), 200, 30)
        b = fade(cache[txt], t / 0.12); x, y = 80, H - 100 - b.height; fr.paste(b, (x, y), b)
        if c.get("label"):
            f = F(DIN, 54); l = c["label"].upper(); d = ImageDraw.Draw(fr, "RGBA"); d.polygon([(x + 44, y - 40), (x + 74 + f.getlength(l), y - 40), (x + 62 + f.getlength(l), y + 26), (x + 32, y + 26)], fill=(10, 10, 12, 215)); d.text((x + 54, y - 32), l, font=f, fill=CREAM)
    return paint


def over_ticket(c, color, frames):
    at = c.get("at", 0.25); keep = {}
    def paint(fr, i):
        t = i / FPS - at
        if t < 0: return
        k = min(t, 1.3)
        if k not in keep: a = ticket_art(c, color, k); keep.clear(); keep[k] = shade(a.resize((640, int(640 * a.height / a.width)), Image.LANCZOS), 14, (4, 10), 200, 40).rotate(-2.5, Image.BICUBIC, expand=True)
        b = fade(keep[k], t / 0.12); x = 60 if c.get("side", "right") == "left" else W - b.width - 60; fr.paste(b, (x, 50 - int(60 * (1 - ease(t / 0.25)))), b)
    return paint


def over_circle(c, color, frames):
    """Marker ring drawn around the player, then it follows him; name flag on the free side."""
    import cv2
    at = int(c.get("at", 0.3) * FPS); R = c.get("r", 0.16) * H; st = {"p": np.array([c["xy"][0] * W, c["xy"][1] * H], float), "g": None}; nm = c["name"].upper(); f = F(DIN, 70); fs = F(DIN, 42); K = 3
    k = tuple(color) if sum(color) < 560 else (30, 34, 44)
    def paint(fr, i):
        g = cv2.cvtColor(np.asarray(fr.resize((W // K, H // K), Image.BILINEAR)), cv2.COLOR_RGB2GRAY)
        if i > at and st["g"] is not None and not c.get("still"):  # follow: median motion of the corners inside the ring
            m = np.zeros_like(g); cv2.ellipse(m, tuple(int(v / K) for v in st["p"]), (int(R / K * .7), int(R / K * .7)), 0, 0, 360, 255, -1); pts = cv2.goodFeaturesToTrack(st["g"], 60, 0.01, 4, mask=m)
            if pts is not None:
                q, ok, _ = cv2.calcOpticalFlowPyrLK(st["g"], g, pts, None, winSize=(25, 25), maxLevel=3); bk, ok2, _ = cv2.calcOpticalFlowPyrLK(g, st["g"], q, None, winSize=(25, 25), maxLevel=3)
                good = (ok[:, 0] == 1) & (ok2[:, 0] == 1) & (np.abs(bk - pts).max(-1)[:, 0] < 1.0)
                if good.sum() >= 5: st["p"] += np.median((q - pts)[good][:, 0], 0) * K
        st["g"] = g; t = (i - at) / FPS
        if t < 0: return
        S = 2; cx, cy = st["p"]; p = ease(t / 0.35); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); L = Image.new("L", (int(R * 2.6) * S, int(R * 2.6) * S), 0); d = ImageDraw.Draw(L); o = L.width / 2
        a = np.linspace(-2.2, -2.2 + 2 * math.pi * 1.08 * p, max(2, int(900 * p))); rr = R * S * (1 + 0.045 * np.linspace(0, p, len(a)) - 0.02); xs, ys = o + rr * np.cos(a), o + rr * 0.94 * np.sin(a)
        for j, (u, v) in enumerate(zip(xs, ys)): z = S * (4.5 + 1.8 * math.sin(j / 145)); d.ellipse((u - z, v - z, u + z, v + z), fill=255)
        L = L.resize((L.width // S, L.height // S), Image.LANCZOS); pos = (int(cx - L.width / 2), int(cy - L.height / 2))
        lay.paste((0, 0, 0, 150), (pos[0] + 4, pos[1] + 5), L.filter(ImageFilter.GaussianBlur(4)).point(lambda v: v * 150 // 255)); lay.paste(CREAM + (255,), pos, L.filter(ImageFilter.MaxFilter(7))); lay.paste(readable(color) + (255,), pos, L); fr.paste(lay, (0, 0), lay)
        q = ease((t - 0.25) / 0.25)
        if q > 0:
            st.setdefault("right", cx < W * 0.55); w = f.getlength(nm) + 70; r = st["right"]; x = cx + R + 60 if r else cx - R - 60 - w; x = min(max(x, 40), W - w - 40); y = min(max(cy - R * 0.55, 40), H - 190); vis = w * q; d = ImageDraw.Draw(fr, "RGBA")
            ex, ey = (cx + R * 0.93, cy - R * 0.3) if r else (cx - R * 0.93, cy - R * 0.3); d.line((ex, ey, x if r else x + w, y + 44), fill=CREAM, width=5); l = x if r else x + w - vis
            d.polygon([(l + 12, y), (l + vis, y), (l + vis - 12, y + 88), (l, y + 88)], fill=k + (245,))
            if q > 0.7: d.text((x + 34, y + 13), nm, font=f, fill=CREAM)
            if q >= 1 and c.get("sub"): sw = fs.getlength(c["sub"].upper()); d.rectangle((x + 20, y + 94, x + 52 + sw, y + 148), fill=(10, 10, 12, 210)); d.text((x + 36, y + 102), c["sub"].upper(), font=fs, fill=GOLD)
    return paint


OVERS = {"led": over_led, "ticket": over_ticket, "circle": over_circle}


def overlay(src, out, frames, c, color):
    """Second pass over a finished shot: decode, paint, encode with the same frame count."""
    fn = OVERS[c["type"]](c, color, frames); wr = Writer(out, frames)
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    for i in range(frames):
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: raise SystemExit(f"overlay: {src} has only {i} of {frames} frames")
        fr = Image.frombytes("RGB", (W, H), buf); fn(fr, i); wr.put(fr)
    p.stdout.close(); p.wait(); wr.close()
