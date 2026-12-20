#!/usr/bin/env python3
"""Word timings for script/voiceover.mp3 -> transcript/words.json (faster-whisper small.en, CPU int8).
Skips if words.json already exists for this exact audio (hash stored alongside).
Then compares against script/script.txt and lists skipped / extra words with times."""
import difflib, hashlib, json, os, re, sys
from pathlib import Path

os.environ["PYTHONUTF8"] = "1"
ROOT = Path(__file__).resolve().parent.parent
audio, out = ROOT / "script" / "voiceover.mp3", ROOT / "transcript" / "words.json"
h = hashlib.sha256(audio.read_bytes()).hexdigest()
hf = out.with_suffix(".sha256")

if out.exists() and hf.exists() and hf.read_text() == h:
    print("words.json already matches this audio: not transcribing again")
else:
    from faster_whisper import WhisperModel
    m = WhisperModel(sys.argv[1] if len(sys.argv) > 1 else "small.en", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(str(audio), word_timestamps=True, beam_size=5, vad_filter=False)
    words = [{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)} for s in segs for w in s.words]
    out.write_text(json.dumps(words, indent=1)); hf.write_text(h)
    print(f"{len(words)} words, last ends at {words[-1]['end']}s")

words = json.loads(out.read_text())
script = ROOT / "script" / "script.txt"
if script.exists():
    norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower())
    a = [norm(w) for w in script.read_text().split() if norm(w)]
    b = [norm(w["word"]) for w in words]
    issues = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal": continue
        t = words[min(j1, len(words) - 1)]["start"]
        print(f"{t:6.2f}s  {op:7s} script: {' '.join(a[i1:i2]) or '-'}  |  heard: {' '.join(b[j1:j2]) or '-'}")
        issues += 1
    print(f"{issues} difference(s) vs script")
