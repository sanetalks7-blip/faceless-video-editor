#!/usr/bin/env python3
"""AI upscale (Real-ESRGAN x4plus, ONNX) for soft photos and SD clips.

  upscale.py image IN.png OUT.png [--max 2400]     # 4x, then shrink so the long side <= max
  upscale.py clip IN.mp4 OUT.mp4 [--height 1080]   # every frame, audio dropped

The model takes fixed 64x64 tiles; tiles overlap by 8 px and are blended.
Model: ~/.local/models/realesrgan_x4plus.onnx (Hugging Face imgdesignart/realesrgan-x4-onnx).
"""
import argparse, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
import onnxruntime as ort

MODEL = Path.home() / ".local/models/realesrgan_x4plus.onnx"
T, O = 64, 8
_sess = None


def sess():
    global _sess
    if _sess is None:
        _sess = ort.InferenceSession(str(MODEL), providers=["CoreMLExecutionProvider", "CPUExecutionProvider"])
    return _sess


def up4(rgb):
    """rgb uint8 HxWx3 -> uint8 4Hx4Wx3"""
    h, w = rgb.shape[:2]
    pad_h, pad_w = max(T, h), max(T, w)
    src = np.zeros((pad_h, pad_w, 3), np.float32)
    src[:h, :w] = rgb / 255.0
    out = np.zeros((pad_h * 4, pad_w * 4, 3), np.float32)
    wgt = np.zeros((pad_h * 4, pad_w * 4, 1), np.float32)
    step = T - 2 * O
    ys = list(range(0, pad_h - T + 1, step)) or [0]
    xs = list(range(0, pad_w - T + 1, step)) or [0]
    if ys[-1] != pad_h - T: ys.append(pad_h - T)
    if xs[-1] != pad_w - T: xs.append(pad_w - T)
    ramp = np.ones(T * 4, np.float32)
    r = np.linspace(0.05, 1, O * 4, dtype=np.float32)
    ramp[:O * 4], ramp[-O * 4:] = r, r[::-1]
    mask = (ramp[:, None] * ramp[None, :])[..., None]
    s = sess(); name = s.get_inputs()[0].name
    for y in ys:
        for x in xs:
            tile = src[y:y + T, x:x + T].transpose(2, 0, 1)[None]
            res = s.run(None, {name: tile})[0][0].transpose(1, 2, 0)
            out[y * 4:(y + T) * 4, x * 4:(x + T) * 4] += res * mask
            wgt[y * 4:(y + T) * 4, x * 4:(x + T) * 4] += mask
    out = out / np.maximum(wgt, 1e-6)
    return (np.clip(out[:h * 4, :w * 4], 0, 1) * 255 + 0.5).astype(np.uint8)


def do_image(a):
    im = Image.open(a.inp).convert("RGB")
    t = time.time()
    big = Image.fromarray(up4(np.asarray(im)))
    if max(big.size) > a.max:
        k = a.max / max(big.size)
        big = big.resize((round(big.width * k), round(big.height * k)), Image.LANCZOS)
    big.save(a.out)
    print(f"{a.inp} {im.size} -> {big.size} in {time.time()-t:.1f}s")


def do_clip(a):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,r_frame_rate", "-of", "csv=p=0", a.inp],
                           capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h, fps = int(probe[0]), int(probe[1]), probe[2]
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.inp, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    H = a.height; W = round(w * 4 * H / (h * 4) / 2) * 2
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{w*4}x{h*4}", "-r", fps, "-i", "-", "-vf", f"scale={W}:{H}:flags=lanczos",
                            "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", a.out],
                           stdin=subprocess.PIPE)
    n, t = 0, time.time()
    while True:
        buf = dec.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        enc.stdin.write(up4(np.frombuffer(buf, np.uint8).reshape(h, w, 3)).tobytes()); n += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    print(f"{a.inp} {w}x{h} -> {W}x{H}, {n} frames in {time.time()-t:.0f}s")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["image", "clip"])
    p.add_argument("inp"); p.add_argument("out")
    p.add_argument("--max", type=int, default=2400)
    p.add_argument("--height", type=int, default=1080)
    a = p.parse_args()
    (do_image if a.mode == "image" else do_clip)(a)
