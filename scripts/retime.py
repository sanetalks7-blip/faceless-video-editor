#!/usr/bin/env python3
"""retime.py VIDEO.mp4 ...: closes one-frame timestamp gaps so the picture stays on the voice (30 fps).
Copies picture and sound without re-encoding; replaces the file only if every packet is unchanged and the gaps are gone."""
import os, subprocess, sys
FPS = 30


def packets(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=time_base:packet=pts,dts", "-of", "csv", f], check=True, capture_output=True, text=True).stdout.split()
    pk = [tuple(int(v) for v in l.split(",")[1:3]) for l in o if l.startswith("packet")]
    tb = [l.split(",")[1] for l in o if l.startswith("stream")][0]
    return pk, int(tb.split("/")[1]) // (FPS * int(tb.split("/")[0]))


def gaps(v, u):
    """(value after the gap, extra ticks) for each step longer than one frame"""
    return [(b, b - a - u) for a, b in zip(v, v[1:]) if b - a != u]


def hashes(f):
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", f, "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-f", "streamhash", "-hash", "md5", "-"], check=True, capture_output=True, text=True).stdout


for f in sys.argv[1:]:
    pk, u = packets(f)
    gp, gd = gaps(sorted(p for p, _ in pk), u), gaps([d for _, d in pk], u)
    if not gp and not gd: print(f, "no gaps"); continue
    if any(x < 0 for _, x in gp + gd): sys.exit(f"{f}: overlapping timestamps, not touched")
    ex = lambda n, g: n + "".join(f"-{x}*gte({n}\\,{at})" for at, x in g)
    tmp = f[:-4] + ".retime.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-map", "0", "-c", "copy", "-bsf:v", f"setts=pts={ex('PTS', gp)}:dts={ex('DTS', gd)}:duration={u}",
                    "-movflags", "+faststart", tmp], check=True)
    n, u2 = packets(tmp); s = sorted(p for p, _ in n)
    ok = len(n) == len(pk) and not gaps(s, u2) and s[0] == 0 and all(p >= d for p, d in n) and hashes(tmp) == hashes(f)
    if not ok: sys.exit(f"{f}: check failed, original kept ({tmp})")
    os.replace(tmp, f); print(f, f"closed {len(gp)} gaps, {len(n)} frames, last at {s[-1] / u2 / FPS:.3f}s")
