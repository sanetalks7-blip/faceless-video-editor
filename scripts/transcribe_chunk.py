#!/usr/bin/env python3
"""transcribe_chunk.py audio.mp3 out.json: word timings of one voice part (run several at once)."""
import json, sys
from faster_whisper import WhisperModel
m = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=2)
segs, _ = m.transcribe(sys.argv[1], word_timestamps=True, beam_size=5, vad_filter=False)
w = [{"word": x.word.strip(), "start": round(x.start, 3), "end": round(x.end, 3)} for s in segs for x in s.words]
json.dump(w, open(sys.argv[2], "w"), indent=1); print(sys.argv[2], len(w), "words")
