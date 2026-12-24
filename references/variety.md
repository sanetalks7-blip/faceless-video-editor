# Variety: every video a little different

The user's main goal for this skill (NHL documentary niche, 2026-12-21): **no two videos should look the same.** Each new video:

1. Re-studies the niche: 2–4 recent competitor videos (outliers first), hook minute + one middle minute. Note any treatment we don't have yet (a caption look, a card, a transition, a sound idea, an intro trick).
2. Introduces at least 2–3 new treatments from that study, built into `build.py` / `fx.py` as new keys so they stay reusable.
3. Changes the mix of existing ones: caption palette/placement, number-card design, which transitions lead. Never ship the exact look of the previous video.
4. Records what it used in the log below.

Hard rules that stay in every video:
- Every shot shows the person or thing the line is about (`shot-quality.md`).
- Never hold a low-quality image (a TV frame grab, a soft photo) still for 2–3 s. `part.py` turns frames grabbed from video into the moving footage itself when the shot before the next cut is long enough; a source can opt out with `"keep_still": true`. Number cards play moving footage inside the frame.
- The hook (first ~6 s) is bright and colourful: high-quality colour photos or colour footage, never old grainy B&W film, even when the story is old (video 3: the Stanley Cup on a bold gradient). Shot 1 is full screen, not a small card.
- The first ~45 s use only sharp photos (1200 px+) or 720p+ footage, no old TV recordings (user, 2026-12-23).
- Variety is for the picture only: the music is locked (`music.md`).
- Music and a sound layer are always on (music.py with `dips` before each number card; SFX from `fx.sfx`).

## Toolbox (build.json / plan `fx` keys)

| key | what it does |
|---|---|
| `entry_card` | team-colour panel: big number pops in, name types on, gold line with team · year, footage playing in a tilted frame; hit + whoosh |
| `cap` | caption style: `top` (classic top-left serif), `stamp` (date/number in a dark box with a red bar), `tag` (lower-left name tag, gold rule). part.py picks automatically: digits → stamp, short name → tag. Light backgrounds get a dark box automatically |
| `punch` | big centred italic phrase over the blurred, darkened shot; words appear on the voice; `red` word indexes. One per entry (its key line) |
| `trans` | `whip`, `leak`, `dip`, `glitch`; part.py adds one about every 5 shots, glitch before full-screen cards |
| `freeze` | `{"at": s, "circle": [x, y, r]}` clip plays, then freezes in B&W with a white flash, push-in, optional red ring; impact sound |
| pick `slow` | `0.45` = slow-motion replay (frame blending); use for the key moment after the real-speed version |
| `sound` | clip's own audio under the voice at the given LUFS (e.g. -22) — key moments only (hits, crowd, the incident) |
| `parallax` | 2.5D move for 1–2 hero photos per entry |
| `photo_card` | part.py makes about half the plain stills photo cards (alternating tilt), never two cards in a row |
| `headline`, `paper`, `count` | as before |
| `card`, `over` | evidence presets: LED number, score, ticket date, word-by-word quote, photo + facts, highlighted newspaper, ledger, table; LED, ticket and follow-the-player circle on footage. Use when the line needs one: `presets.md` |
| `split` | three-panel split screen: `[{"file", "in", "x", "box"}]` |
| `sign` | full-screen neon sign (video 4) |
| `mood` | `cold` or `bw` with a heavy vignette, for sad moments |
| plan `entry_style: "neon"`, `number_cap: "neon"` | video 4's neon number cards and captions; off unless the plan asks |
| plan `no_upscale: [n]` | photo is already sharp (1200 px+): keep it away from the sharpener, which would make it look painted |

## Log

| video | new this time |
|---|---|
| 1 (IceFlix-style career story) | classic serif captions, photo/headline/paper cards, counters, film texture, map zoom |
| 2 (Always Drunk 70s) | parts workflow, three-track mood music |
| 3 (Banned For Life) | number cards with footage, 3 caption styles + auto contrast, punch phrases, transitions, freeze/slow-mo key moment, synthesised SFX + clip sound, music dips before entries, no long-held TV stills |
| 4 (Partied Harder) | neon captions, number cards and signs, split screens, cold/bw mood, all-sharp opening |
| next | evidence presets available (`presets.md`); not used in a published video yet |
