#!/usr/bin/env python3
"""Join script/intro.mp3 + 0.4 s silence + script/parts_body/*.mp3 -> script/voiceover.mp3, and merge
transcript/chunks/partNN.json into transcript/words.json. Skipped lines ("Number eight, X") are filled in
from the script between their neighbours' times. Prints entry start times. --dry: times only."""
import difflib, hashlib, json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import voiceover as v
GAP = 0.4
norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower())
ps = sorted(Path("script/parts_body").glob("part*.mp3")); texts = v.parts(Path("script/body.txt").read_text().strip())
dry = "--dry" in sys.argv
if len(ps) != len(texts) and not dry: sys.exit(f"{len(ps)} of {len(texts)} parts recorded")
items = [(Path("script/intro.mp3"), Path("script/intro.txt").read_text())] + list(zip(ps, texts))
# decoded length, not the mp3 header: this is what the joined file will really hold
def dur(f):
    return len(subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(f), "-f", "s16le", "-ac", "1", "-ar", "44100", "-"])) / 88200
words, off = [], 0.0
for i, (f, text) in enumerate(items):
    c = json.loads(Path(f"transcript/chunks/part{i:02d}.json").read_text()); d = dur(f)
    a = [w for w in text.split() if norm(w)]; out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [norm(x) for x in a], [norm(x["word"]) for x in c], autojunk=False).get_opcodes():
        if op == "delete" and i2 - i1 >= 3:
            s = c[j1 - 1]["end"] if j1 else 0.0; e = c[j1]["start"] if j1 < len(c) else d
            s = min(s + 0.6, e); st = (e - s) / (i2 - i1)
            out += [{"word": x, "start": s + k * st, "end": s + (k + 1) * st, "filled": True} for k, x in enumerate(a[i1:i2])]
        out += c[j1:j2]
    words += [{**w, "start": round(w["start"] + off, 3), "end": round(w["end"] + off, 3)} for w in out]
    print(f"{f.name:12s} starts {off:8.2f}  length {d:7.2f}")
    off += d + (GAP if i == 0 else 0)
print(f"total {off:.2f}s, {len(words)} words, {sum('filled' in w for w in words)} filled in")
T = [norm(w["word"]) for w in words]
num = {"10": "ten", "9": "nine", "8": "eight", "7": "seven", "6": "six", "5": "five", "4": "four", "3": "three", "2": "two", "1": "one"}
for k in range(len(T) - 1):
    n = num.get(T[k + 1], T[k + 1])
    if T[k] == "number" and n in num.values(): print(f"{words[k]['start']:8.2f}  number {n} {' '.join(w['word'] for w in words[k+2:k+5])}")
if dry:
    Path("transcript/words.json").write_text(json.dumps(words, indent=1))  # partial, same times as the final join
else:
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + sum((["-i", str(f)] for f, _ in items), []) + ["-filter_complex",
        f"[0:a]aresample=44100,apad=pad_dur={GAP}[a0];" + "".join(f"[{i}:a]aresample=44100[a{i}];" for i in range(1, len(items))) +
        "".join(f"[a{i}]" for i in range(len(items))) + f"concat=n={len(items)}:v=0:a=1[o]", "-map", "[o]", "-c:a", "libmp3lame", "-b:a", "192k", "script/voiceover.mp3"], check=True)
    Path("transcript/words.json").write_text(json.dumps(words, indent=1))
    Path("transcript/words.sha256").write_text(hashlib.sha256(Path("script/voiceover.mp3").read_bytes()).hexdigest())
    print("wrote script/voiceover.mp3 and transcript/words.json")
