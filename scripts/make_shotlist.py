#!/usr/bin/env python3
"""Build transcript/shotlist.json from beat definitions (start time, idea, show, type), snapped to 30 fps."""
import json, os, subprocess
from pathlib import Path
os.environ["PYTHONUTF8"] = "1"
ROOT = Path(__file__).resolve().parent.parent
FPS = 30
words = json.loads((ROOT / "transcript/words.json").read_text())
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ROOT / "script/voiceover.mp3")]))
beats = json.loads((ROOT / "transcript/beats.json").read_text())
snap = lambda t: round(t * FPS) / FPS
out = []
for i, b in enumerate(beats):
    s = 0.0 if i == 0 else b["start"]
    e = beats[i + 1]["start"] if i + 1 < len(beats) else dur
    s, e = snap(s), snap(e)
    line = " ".join(w["word"] for w in words if s - 0.05 <= w["start"] < e - 0.05)
    out.append({"n": i + 1, "start": s, "end": e, "frames": round((e - s) * FPS), "line": line, **{k: b[k] for k in ("idea", "show", "type")}, **({"text": b["text"]} if b.get("text") else {})})
(ROOT / "transcript/shotlist.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(f"{len(out)} shots, {sum(x['frames'] for x in out)} frames, avg {dur/len(out):.2f}s")
