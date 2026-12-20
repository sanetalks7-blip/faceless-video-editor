#!/usr/bin/env python3
"""
# Copied from ~/Desktop/tech-documentaries (user's own tool). Model: Depth Anything V2 Small, Apache-2.0.
Photo -> 3D parallax clip (2.5D camera move) using Depth Anything V2 Small.

  python3 parallax.py <image> <out.mp4> [--move push|pull|pan_left|pan_right|rise|orbit]
                       [--seconds 4] [--strength 1.0] [--fps 30] [--size 1920x1080]
                       [--seed 0] [--save-depth depth.png]

How it works: the model guesses how far away every pixel is. Near pixels move more than far
pixels when the virtual camera moves, which makes a still photo feel filmed.
Model: Depth-Anything-V2-Small (Apache-2.0). Larger versions are non-commercial: do not swap them in.
"""
import argparse
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

os.environ["PATH"] = f"{Path.home()}/.local/bin:" + os.environ.get("PATH", "")      # ffmpeg, yt-dlp
os.environ.setdefault("SSL_CERT_FILE", "/etc/ssl/cert.pem")                    # static ffmpeg has no CA list
TOOL_DIR = Path(__file__).resolve().parent
MODEL = TOOL_DIR / "models" / "depth_anything_v2_small.onnx"
MODEL_URL = ("https://huggingface.co/onnx-community/depth-anything-v2-small/"
             "resolve/main/onnx/model.onnx")


def need(mod, pipname=None):
    try:
        return __import__(mod)
    except ImportError:
        sys.exit(f"Missing {mod}. Run: python3 -m pip install --user {pipname or mod}")


cv2 = need("cv2", "opencv-python-headless")
ort = need("onnxruntime")


def ensure_model():
    if MODEL.exists() and MODEL.stat().st_size > 50_000_000:
        return
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading Depth Anything V2 Small (~100 MB, once)...")
    import urllib.request
    urllib.request.urlretrieve(MODEL_URL, MODEL)


def estimate_depth(img_bgr, short_side=518):
    """Returns float32 depth in 0..1, 1 = nearest. Same size as input."""
    ensure_model()
    h, w = img_bgr.shape[:2]
    s = short_side / min(h, w)
    nh, nw = int(round(h * s / 14)) * 14, int(round(w * s / 14)) * 14
    x = cv2.resize(img_bgr, (nw, nh), interpolation=cv2.INTER_CUBIC)[:, :, ::-1].astype(np.float32) / 255
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    sess = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    d = sess.run(None, {sess.get_inputs()[0].name: x})[0][0]
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1).astype(np.float32)
    # soften edges so the warp doesn't tear at object borders
    d = cv2.GaussianBlur(d, (0, 0), sigmaX=max(w, h) / 400)
    # grow the foreground slightly (avoids halos of background around people/objects)
    k = max(3, int(max(w, h) / 300) | 1)
    d = cv2.dilate(d, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    return d


def ease(t):
    # gentle ease-in-out (sine), blended with linear so motion never stops dead
    return 0.65 * (0.5 - 0.5 * math.cos(math.pi * t)) + 0.35 * t


MOVES = {
    #            start(dx, dy, zoom)   end(dx, dy, zoom)   dx/dy in fraction of width for NEAR pixels
    "push":      ((0.0, 0.0, 1.00), (0.0, 0.0, 1.07)),
    "pull":      ((0.0, 0.0, 1.07), (0.0, 0.0, 1.00)),
    "pan_left":  ((0.018, 0.0, 1.03), (-0.018, 0.0, 1.03)),
    "pan_right": ((-0.018, 0.0, 1.03), (0.018, 0.0, 1.03)),
    "rise":      ((0.0, 0.014, 1.03), (0.0, -0.014, 1.04)),
    "orbit":     ((-0.016, 0.006, 1.02), (0.016, -0.004, 1.05)),
}


def render(img_path, out_path, move="push", seconds=4.0, strength=1.0, fps=30,
           size=(1920, 1080), save_depth=None):
    img = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    if img is None:
        sys.exit(f"Can't read {img_path}")
    W, H = size
    over = 1.12                                   # overscan so edges never show
    ih, iw = img.shape[:2]
    s = max(W * over / iw, H * over / ih)
    img = cv2.resize(img, (int(iw * s), int(ih * s)), interpolation=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA)
    ih, iw = img.shape[:2]
    depth = estimate_depth(img)
    if save_depth:
        cv2.imwrite(str(save_depth), (depth * 255).astype(np.uint8))

    (sx, sy, sz), (ex, ey, ez) = MOVES[move]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = iw / 2, ih / 2
    n = int(round(seconds * fps))
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
                           "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(out_path)],
                          stdin=subprocess.PIPE)
    # far pixels still move a little (25%), near pixels move fully
    for f in range(n):
        t = ease(f / max(n - 1, 1))
        dx = (sx + (ex - sx) * t) * iw * strength
        dy = (sy + (ey - sy) * t) * ih * strength * (iw / ih) / (16 / 9)
        z = sz + (ez - sz) * t
        # start from the plain zoom mapping, then two fixed-point passes to look up
        # depth at the source position (output pixel -> source pixel)
        mx = cx + (xx - W / 2) / z
        my = cy + (yy - H / 2) / z
        for _ in range(2):
            d = cv2.remap(depth, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            k = 0.25 + 0.75 * d                    # sideways move: near 100%, far 25%
            z_eff = 1 + (z - 1) * (0.35 + 0.65 * d)  # dolly: near layers grow faster than far ones
            mx = cx + (xx - W / 2) / z_eff - dx * k
            my = cy + (yy - H / 2) / z_eff - dy * k
        frame = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"saved {out_path}  ({move}, {seconds}s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("out")
    ap.add_argument("--move", default="push", choices=list(MOVES) + ["random"])
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--strength", type=float, default=1.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--save-depth")
    a = ap.parse_args()
    move = a.move
    if move == "random":
        import random
        random.seed(a.seed or hash(a.image) % 10000)
        move = random.choice(list(MOVES))
    W, H = map(int, a.size.lower().split("x"))
    render(a.image, a.out, move, a.seconds, a.strength, a.fps, (W, H), a.save_depth)


if __name__ == "__main__":
    main()
