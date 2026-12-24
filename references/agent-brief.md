# Brief for footage helper agents (copy, fill in the <...> parts)

Project folder: <absolute path>. You find footage and write a shot plan for: <entries>. You do NOT render, and you do NOT edit transcript/beats.json, picks.json or build.json.

## Read first
- The skill's references/shot-quality.md and references/examples/*.jpg (the approved look).
- script/script.txt (your entry) and transcript/words.json (word times on the voiceover).
- transcript/picks.json "sources" (footage already downloaded) and the other plans in transcript/proposals/, so nothing is used twice.

## Rules
- Every shot shows the person or thing the line is about. Only truly general lines may use other people of the era doing the same action.
- Ranking: subject doing the action > (general lines only) era people doing it > real photo of the subject > text card.
- No stock, watermarks, burned-in captions or footage from other faceless channels. Never work around a "confirm you're not a bot" check: skip that video.
- 720p+. Lower only for a one-of-a-kind moment.
- No image twice, even cropped differently. Out of material: merge lines into a longer shot.
- Shots 2.5-4 s. A clip needs that much footage with no scene cut, or at least 70% of it.
- Clips that hold a still photo need `clip_move`.
- Captions only for dates, numbers and names the voice says, and only if they match the footage.
- At most one full-screen text card per 30 s, never two in a row. About 1 shot in 4 can be a photo card.
- Check who is in the frame. If you can't confirm it, list the shot under "weak".
- Check claims about real people against period sources, and list any conflict with the script under "weak" so the user can decide.

## Output: transcript/proposals/<entry>.json
```json
{"entry": "#9 Name", "start": 394.0, "end": 498.6,
 "sources": {"B9A": {"file": "clips/_search/<id>_hq.mp4", "title": "...", "site": "Channel (YouTube)", "link": "https://www.youtube.com/watch?v=<id>"}},
 "beats": [{"start": 394.0, "line": "exact words",
   "must": {"subject": "...", "action": "...", "fallback": "..."},
   "pick": {"src": "B9A", "in": 12.3, "kind": "clip", "what": "what the viewer sees"},
   "text": "optional caption", "fx": {}}],
 "weak": ["time: what is missing and what you used instead"]}
```
- `kind`: clip, still (a frame of a video) or photo. `pick.end` overrides a false scene cut. `"no_time": true` on a source leaves the time out of its credit link (for a trimmed download).
- `fx.card` / `fx.over` (LED number, score, ticket, quote, photo + facts, newspaper, ledger, table, player circle): only when the line needs one; read references/presets.md for the choice, limits and format.
- `fx`: `photo_move: ["push"|"pull", null or [x0,y0,x1,y1]]`, `photo_card: {"tilt": 1.2, "drift": -1}`, `clip_move: "push"|"pull"|"pan"`, `count: [0, 32]` (the caption must contain the plain number; a comma breaks it), `logo_crop: "crop=iw*0.8:ih*0.8:0:0"` (clips only; crop stills with the photo_move box), `headline: {"label", "lines"}`, `paper: {"label", "strips", "red"}`.
- A beat starts 0.08 s before its first word. Entries must meet exactly. The last entry ends at the voice file's real length, not at the last word's time.
- The "Number N" heading may be missing from words.json: check by ear or transcribe those seconds again.
