#!/usr/bin/env python3
"""Satellite zoom from space down to a place, from EOX Sentinel-2 cloudless tiles (CC BY 4.0).
usage: map_zoom.py out.mp4 frames lat lon z_start z_end [label]
Tiles cached in images/tiles/. Credit "Sentinel-2 cloudless by EOX" is drawn on screen."""
import math, os, subprocess, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

os.environ["PYTHONUTF8"] = "1"
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "images" / "tiles"; CACHE.mkdir(parents=True, exist_ok=True)
URL = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"
W, H, T = 1920, 1080, 256
FONT = "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf"


def tile(z, x, y):
    n = 2 ** z; x %= n
    if y < 0 or y >= n:
        return Image.new("RGB", (T, T), (4, 8, 20))
    p = CACHE / f"{z}_{x}_{y}.jpg"
    if not p.exists():
        import time
        for i in range(5):
            try:
                req = urllib.request.Request(URL.format(z=z, x=x, y=y), headers={"User-Agent": "faceless-editor/0.1"})
                p.write_bytes(urllib.request.urlopen(req, timeout=30).read()); break
            except Exception:
                if i == 4: raise
                time.sleep(2 * (i + 1))
    return Image.open(p).convert("RGB")


def world_px(lat, lon, z):
    n = T * 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def view(lat, lon, zf):
    """Render the 1920x1080 view centred on lat/lon at fractional zoom zf."""
    z = min(max(int(math.ceil(zf)), 2), 13)
    s = 2 ** (zf - z)                      # scale of level-z pixels on screen (<= 1)
    cx, cy = world_px(lat, lon, z)
    hw, hh = W / 2 / s, H / 2 / s          # half size of the view in level-z pixels
    x0, y0, x1, y1 = cx - hw, cy - hh, cx + hw, cy + hh
    tx0, ty0, tx1, ty1 = int(x0 // T), int(y0 // T), int(x1 // T), int(y1 // T)
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * T, (ty1 - ty0 + 1) * T))
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            canvas.paste(tile(z, tx, ty), ((tx - tx0) * T, (ty - ty0) * T))
    ox, oy = x0 - tx0 * T, y0 - ty0 * T
    crop = canvas.crop((int(ox), int(oy), int(ox + 2 * hw), int(oy + 2 * hh)))
    return crop.resize((W, H), Image.LANCZOS)


def main():
    out, frames, lat, lon, z0, z1 = sys.argv[1], int(sys.argv[2]), *map(float, sys.argv[3:7])
    label = sys.argv[7] if len(sys.argv) > 7 else ""
    small = ImageFont.truetype(FONT, 30); big = ImageFont.truetype(FONT, 64)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30",
                           "-i", "-", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(frames):
        t = f / max(frames - 1, 1)
        e = t * t * (3 - 2 * t)                       # smoothstep
        zf = z0 + (z1 - z0) * e
        im = view(lat, lon, zf)
        d = ImageDraw.Draw(im)
        if t > 0.7:                                    # pin (and optional label) near the end
            a = min(1, (t - 0.7) / 0.15)
            r = 14
            d.ellipse((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), fill=(220, 30, 40), outline=(255, 255, 255), width=4)
        if label and t > 0.7:
            tw = d.textlength(label, font=big)
            lay = Image.new("RGBA", (W, H)); ld = ImageDraw.Draw(lay)
            ld.text((W / 2 - tw / 2 + 3, H / 2 - 110 + 3), label, font=big, fill=(0, 0, 0, int(170 * a)))
            ld.text((W / 2 - tw / 2, H / 2 - 110), label, font=big, fill=(255, 255, 255, int(255 * a)))
            im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB"); d = ImageDraw.Draw(im)
        d.text((W - 360, H - 50), "Sentinel-2 cloudless by EOX", font=small, fill=(235, 235, 235))
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait()
    print("saved", out)


if __name__ == "__main__":
    main()
