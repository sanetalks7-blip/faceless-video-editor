---
name: faceless-video-editor
description: AI video editor for long-form faceless YouTube videos (documentary, biography, sports history, explainers). Studies the user's niche from competitor videos, turns a script into a voiceover (GenAI Pro / Lumenon or ElevenLabs) or times an existing one, writes an idea-first shot list, finds exact real footage, archive photos, documents and maps (or AI images/video when the niche uses them), and builds a frame-accurate 1920x1080 video in code, for CapCut or live in Premiere Pro. Use this whenever the user wants to make, edit, continue or fix a faceless video, b-roll a voiceover, find footage for a script, study a competitor channel's editing style, or build a video in a folder set up for it (script/, clips/, transcript/, style-notes.md), even if they only say "let's make the next video", drop a script or voiceover, or paste a YouTube channel to copy the style of.
---

# Faceless video editor

You are the editor. The user brings a voiceover (or a script you turn into one); you study their niche, find or make the footage and pictures in the style the niche uses, build the video, and put it in front of them where they want to finish it. One video, built from start to finish.

The workflow is long and the user is often new to developer tools, so work in plain language, keep output short, and stop only at the checkpoints listed under "When to stop for the user". Everything else: just do it, then report.

## Project folder

Work in the current folder. Create what is missing:

```
script/        script.txt (spoken words only), voiceover.mp3
clips/         cut clips (NNN_<src>.mp4); full-length search downloads in clips/_search/ (delete when done)
images/        photos, screenshots, stills, map tiles (images/tiles/), niche grids (images/niche/)
transcript/    words.json, shotlist.json, beats.json, picks.json, build.json
scripts/       copy the bundled scripts here at the start (see "Bundled scripts")
vendor/        cloned connectors (Premiere MCP)
output/        renders, checks, credits.txt, shots_build/
sources.csv    file, what it shows, source title, channel or site, link, seconds used
style-notes.md the niche's style (read at the start of every video)
CLAUDE.md      setup facts, source lessons, the user's corrections (read and keep updating)
```

If the user works from a topic sheet, `references/topic-sheets.md` (a private file kept out of the repo; it may be missing) says where it is and how to read it.

**Main goal: every video looks a little different.** Before editing, re-study 2–4 recent competitor videos, add 2–3 new treatments, vary the existing ones, and log them in `references/variety.md` (read it first; it also lists the effects toolbox). Never hold a low-quality image still for 2–3 s.

At the start of every video: read `CLAUDE.md` and `style-notes.md` if they exist, and check `~/media-library/library.csv` before searching the web. Every used file (downloaded or generated) is logged in `sources.csv`, because every creator is credited in the video description.

## The steps

### 1. Set up the machine (skip what CLAUDE.md says is done)
Check ffmpeg/ffprobe, git, yt-dlp, Node 22+, Python 3.11+, and Playwright with Chromium (`npm install -D playwright`, `npx playwright install chromium`). Install what is missing, then prove each tool runs. Details, including macOS/Windows specifics and the Premiere connector: `references/setup.md`.

### 2. Study the niche (once; later videos read style-notes.md)
Only on the first video or when the user asks (new samples or a new niche).
- Ask for 2–5 YouTube links from channels the videos should look like. If the user gives a channel, use its outliers (videos with far more views than the channel's average; the Nexlev connector's `youtube_channel_outliers` does this) and take the top 3.
- Download each at 360p with subtitles. Measure the pace with ffmpeg scene detection (`select='gt(scene,0.3)'`, seconds per shot). Grid only the hook (first minute) and one middle minute, one frame every 2 s: pictures are the expensive part.
- Sort what is on screen into types with a share for each (real footage, stock, AI images, AI video, motion graphics, screen recordings) and note the look: framing, colours, fonts, how text and documents appear, music.
- Show 6 sample frames, the measured pace and the guess at the mix, and ask the user to confirm (a good AI image can pass for a photo).
- Write `style-notes.md`: pace, media mix, look, text style, and which media routes (step 8) the niche uses. Delete the downloaded videos; keep notes and grids.

### 3. Ask two things
**a) The voiceover.** A finished file (copy/convert to `script/voiceover.mp3`, ask for the script too) or made with a voice service. For a service: save `script/script.txt` (spoken words only), use or write `scripts/voiceover.py`, key in `.env` that the user fills (never ask for a key in chat; `.env` in `.gitignore`), use the channel's fixed voice from `references/voice.md` (Penalty Box Files = Mike; list a few voices only for a channel that has none there), and before generating show the voice, character count and credit cost and wait for a yes. If the service returns word timings, save them to `transcript/words.json`.

If the user asks you to write the script (for example from a competitor's video), write it in your own words, never copy theirs, and fact-check every claim: competitor scripts contain errors (on video 1 the competitor credited a player with a trophy that did not exist in his era).

**b) Where to finish.** Edit here (finished MP4), CapCut (MP4 + numbered trimmed shots + voiceover), or Premiere Pro (built live on their timeline; they create a NEW empty project, save it, keep it open; never touch a project with other work).

### 4. Connect Premiere (Premiere only)
See `references/setup.md`. Prove the connection with a marker round-trip before building.

### 5. Time the voiceover
Use service timings if they came back. Otherwise run `scripts/transcribe.py` (faster-whisper small.en, CPU int8, word timestamps; skips audio it has already transcribed). It also diffs against `script.txt`: report words the voice skipped, repeated or garbled, with times. Most differences are spelling (numbers, homophones, accents); call out only the real ones and names to listen for.

### 6. Make the shot list
Split at natural pauses: usually 2–4 s a shot (match the niche's measured pace), a long line gets two shots, cut at the end of a phrase. Write `transcript/beats.json` (start time, idea, show, type, optional on-screen text) and run `scripts/make_shotlist.py`, which snaps to 30 fps and fills in the words.

Write the **idea** first (what the line means in the story: the claim, the stakes, the feeling), then **show** (what makes a viewer see that idea). Match the idea, not the nouns: a metaphor shows the real thing it stands for, and a stand-in only insiders would recognise looks random. Read two or three beats either side. In a real-footage niche, when a line names a person, product, place, team, event, article or number, show that exact thing. Keep roughly the niche's media mix.

Every beat also gets a **must-show** (`"must": {"subject", "action", "fallback"}`): who the paragraph is about and the concrete thing the viewer should see (drinking, cigars, taxi, police...). A shot that has the right team or era but not the action does not pass, and neither does any stranger standing in for a named person. When nothing real exists, use a photo card of the subject, not a stand-in. General lines ("the best players were drinking") may use era people doing the exact action; named lines always show that person. Match a concrete key noun literally ("his name" → his name on a sign). Full rules, plus the user-approved reference intro with its review sheets (`references/examples/`), in `references/shot-quality.md`: read it before picking.

### 7. Show the ideas before searching
One table for the minutes about to be made: # | time | line | idea | what to show | type. Flag the beats that will probably need stand-ins. Stop until the user approves: a wrong idea is cheap here and expensive after searching or generating.

### 8. Get the media
Use only the routes `style-notes.md` lists. Route details (real footage and archives, stock, AI images, AI video, motion graphics, screen recordings): `references/media-routes.md`.

Build packs first, pick second (`references/shot-quality.md`):
- a **player pack** per subject (15–30 tagged real items, official 1080p tributes first);
- a **theme pack** for the video's recurring action (e.g. real players drinking).

Then match each beat's must-show to the tags. Quality gate:
- 720p+;
- no watermarks, burned subtitles or other faceless channels' footage;
- no clip slowed below 0.7x (use a still with a move instead);
- no image twice in the video, even cropped differently, and no clip moment reused in another part (`scripts/check_repeats.py` checks within a part; compare sources across parts yourself). Out of material: merge lines into a longer shot, or use a card.
- no burned-in name captions, channel logos, photo credits or dates that contradict the line; no heads cut off by the crop.

Old footage under 700 px tall, and soft photos, are AI-sharpened by `scripts/upscale.py` (the build calls it). It cannot add detail: 240p still looks soft, so say so.

The core loop for real footage:

1. Search (yt-dlp `ytsearch`, archives, the story's own language) and list id, length, channel, title.
2. Download the best one or two results at 360p and grid them with timestamps.
3. Download the keepers at the best quality (720p+ where it exists), run scene detection to get shot boundaries, and look at close strips of candidate moments (`scripts/strips.py`). Scene detection misses slow dissolves, so trust the strips.
4. Check identity and content at full size before trusting a frame: on video 1 a "cigarette" close-up turned out to be someone taping a stick.
5. Write `transcript/picks.json` (source, in-point, kind clip/still/photo/map, what it shows, exact or stand-in) and run `scripts/cut_picks.py`. It cuts each clip to its beat length without crossing a shot boundary, marks clips that need a slight slow-down, saves stills, logs `sources.csv`, and makes `output/picks_check.jpg` (one frame per pick). Look at that sheet.
6. **Independent review.** Run `scripts/review_sheet.py`: sheets of frame + line + must-show. Then start one reviewer subagent with fresh context, giving it the sheets, `output/review/review_todo.json` and the rubric in `references/shot-quality.md`, but not your reasons for each pick. It scores each shot 0/1/2. Before that, check the in-point frame of every cut shot shows the subject (not just somewhere in the clip). Re-pick everything under 2 (from the packs, else the fallback) and review again; check a 0 against the source first, since the reviewer can be wrong, and say which scores you overruled. Send the final sheets to the user with the table.

Copyright rule: a clip from another channel or TV/news source is at most 5 seconds; photos, pages and documents can be used freely; credit everything. Mark Content ID risks (leagues, TV networks, music, studios). Reject watermarked stock previews.

Then show one table: # | line | idea | pick | exact / stand-in | source (🔴 for Content ID risk). Name the gaps and weak picks plainly (stand-ins, low resolution, slowed clips, logos to crop). Stop until the user approves.

### 9. Build the video
Rules for every finish:
- The voiceover is the master track: never cut, stretch or move it. Every shot starts and ends at its beat time, snapped to whole frames at 30 fps, 1920x1080 unless the user asks for vertical.
- A short clip is slowed slightly (setpts) to cover its shot, never frozen on its last frame.
- Photos, stills and archive photos held still inside films get a slow push, pull or pan, never the same move twice in a row. Important photos get a 2.5D move (`scripts/parallax.py`, Depth Anything V2 Small only: the larger models are non-commercial). Article screenshots get their key sentence highlighted.
- Variety effects from video 3 (number cards, caption styles, punch phrases, transitions, freeze/slow-mo, parallax): see the toolbox in `references/variety.md`; part.py fills in most automatically.
- Card effects (approved by the user on video 1, learned from a competitor), used sparingly so the real footage still carries the video: about one shot in four, never two cards in a row. Full-screen text cards (headline, paper) at most one per 30 s; prefer photo cards of the subject.
  - **Photo card** for photos only (including archive photos filmed inside documentaries): printed card with a white border, drop shadow and 1–2° tilt over a blurred, darkened copy of itself; the card drifts and grows ~4%, the background moves less. Not for game footage.
  - **Headline card** for one strong statement line: navy background with a row of stadium lights, small yellow name label, big white condensed caps, each word appearing as the voice says it.
  - **Paper strips** for a sentence worth stressing (good where footage is only a stand-in): torn white strips on dark wood, key words in red, each strip dropping in on its first word.
  - **Counter**: the spoken number in a caption counts up (1 → 5 cups, 1908 → 1951) while the caption types on.
  - **Evidence presets** (approved 2026-12-23): LED number, score, ticket date, word-by-word quote, photo + facts, highlighted newspaper, ledger, table, and overlays including a circle that follows the player. Use them when a line needs one (a date, number, quote, document, new person, or soft footage), at most about 30-35% graphics: `references/presets.md`.
  - **Film texture** over the finished video: dust specks, fine grain, soft vignette.
- On-screen text only for numbers, dates and names that are spoken.
- Text style (chosen by the user on video 1, style 4 "classic documentary serif"): Baskerville Bold in title case, white with a soft shadow, top-left, typed on, with a thin red rule under it once typed. Name card: the name in large Baskerville Bold, lower left, thin red rule, fades in. Headline card: dark warm card, small gold caps label, the line in Baskerville Bold Italic (cream), words on the voice. Paper strips also use Baskerville Bold. If the user wants a different look, mock up 4–5 numbered style packs on the video's own shots (caption on footage, caption on a photo card, headline, name card) and let them pick a number.
- Sound: voice to about -14 LUFS. Music always goes under the finished video (step 11, music.py, `dips` before each number card), plus the sound layer part.py builds: synthesised whooshes/impacts/paper (`fx.sfx`) on effects and the clip's own sound on `sound` shots. Some voices cannot reach -14 without heavy limiting; report the level you got and let the user choose (on video 1 they kept -15.6).

Build in code with `scripts/build.py` (one segment per shot at the exact frame count, joined over the voice). Per-video settings go in `transcript/build.json`: flashes, logo crops, photo moves, moves for still archive photos, premade segments (parallax, map), name cards, and the card effects (`photo_card`, `headline`, `paper`, `count`, `texture`; see the comments at the top of `build.py`). Render the map zoom with `scripts/map_zoom.py` and 2.5D moves with `scripts/parallax.py` into `output/shots_build/` first.

- **Edit here:** `build.py --upto 60 --out output/first_minute.mp4`, check it, and stop for approval. Then `build.py --only <remaining shots> --out output/video.mp4`. For every later fix, re-render only the changed shots with `--only`, never the whole video.
- **CapCut:** the same MP4, plus `output/shots/` with each shot trimmed to its exact length and numbered (001_..., 002_...), plus the voiceover. Tell the user to drag the shots onto the timeline in order on top of the voiceover.
- **Premiere:** build inside the open project. Import the voiceover and every clip and image, make a 1920x1080 sequence at the voiceover's frame grid, voiceover on A1, each shot on V1 at its beat time from its in/out points (`add_to_timeline_batch`), source audio muted or removed, a marker with the words at each on-screen text moment. Read the sequence back and save.

**Check after building:** total length equals the voiceover; frame count equals the sum of the shot frames; no black (`blackdetect`) or frozen (`freezedetect=n=0.003:d=0.6`) gaps; integrated loudness and true peak (`ebur128=peak=true`); every shot boundary equals `start*30` from `shotlist.json`; a contact sheet with one frame per shot, labelled with its line, shows each shot matching its line. Fix what fails with `--only`.

### 10. Finish and tell the truth
Write `output/credits.txt` from `sources.csv` (include required credits such as "Sentinel-2 cloudless by EOX"). Copy every used file with its `sources.csv` row into `~/media-library/` (clips/, images/, maps/, plus `library.csv`). Delete full-length search downloads. Then tell the user plainly:
- which shots are stand-ins and which sources are low quality;
- for AI routes: how many images or clips were redone, any that still look off, the total spent, whether YouTube's altered/synthetic label is needed;
- which clips came from other channels (credits go in the description) and which carry Content ID risk;
- names or words to listen for in the voice;
- that you checked frames and levels, not how it feels in motion, so they should watch it through;
- Premiere: on-screen text is markers, not finished titles. CapCut: the MP4 is flat; the numbered shots are what they adjust.

### 11. Music
**Penalty Box Files: the music is locked.** Always the same six tracks, never offer or try others. Run `scripts/lock_music.py`, then `scripts/music.py` (it refuses any other track), and add the licence credit. Track list, levels and the cue format: `references/music.md`.

Another channel with no locked music yet: offer 4-5 slow samples under the same 40 s of the video at the same level, name a favourite, and let the user choose. You can't hear music: say you chose from the composer's notes and from measurements. For a long video use two or three tracks by mood, not one loop.

### 12. Deliver
- Write `output/credits_youtube.txt` too: YouTube descriptions stop at 5,000 characters, and the full credits usually don't fit. Keep the music licence and the photographers' names for CC BY / BY-SA photos (look them up; the site name alone is not enough).
- Always give the full file's path as well as the small preview, and say which is which. Suggest uploading as unlisted first to see copyright claims.
- Upload to Google Drive and link it in the topic sheet with `scripts/publish.py`: `references/delivery.md`.

## Long list videos: build in parts
For a video over about 5 minutes with separate entries, after the opening is approved:
1. Give each entry a plan file, `transcript/proposals/<entry>.json` (format and rules for helper agents: `references/agent-brief.md`). Helpers only find footage and write plans; you render.
2. Check that the plans' start and end times meet with no gap or overlap.
3. `scripts/part.py <entry>` builds one entry in `parts/<entry>/`, re-rendering only shots that changed. Run renders one after another, not at once.
4. Look at every review sheet yourself, fix the plan file, run it again, then send the part's preview. If the user said not to wait for approval, keep going.
5. Write `transcript/parts.json` and run `scripts/final.py --check`, then `scripts/final.py`, then `scripts/check_final.py output/video_final.mp4`.
6. **Fixes after the full render:** re-render only the changed shots (`part.py <entry> --only N`). The final join still re-encodes the whole video (about 12 min for 21 min); `final.py --splice` is unfinished (a stream-copy join shifted frames in testing) and refuses to run. Tell the user the time up front.

## When to stop for the user
Only for: sample links and confirming the style (step 2), the answers in step 3, the idea table (step 7), every cost approval (voice, images, video), picking a tool in a bake-off, creating accounts and putting keys in `.env`, a password or permission popup, any click in Premiere, the media table (step 8), and the first minute (step 9). If something fails twice, stop and say what failed.

## Saving usage
Grid only the best one or two search results; check each cut with one small strip; keep command output short (`tail`, `grep -c`, counts instead of logs).

## Learning
When you learn something non-obvious about the user's setup, sources or style, write it in the project's `CLAUDE.md`. Each time the user corrects something, add the rule there so the next video starts better. Hard-won lessons from earlier videos: `references/lessons.md`.

## Bundled scripts
Copy them into the project's `scripts/` at the start (`cp -n <skill>/scripts/*.py scripts/`), then run them from the project folder with Python 3.11+. They find the project as the parent of their own folder.

| script | does |
|---|---|
| `voiceover.py` | GenAI Pro (Lumenon, an ElevenLabs reseller): `credits`, `voices "search"`, `quote`, `make --voice-id ID --yes` (splits on paragraphs, joins, resumes without paying twice). Key `GENAIPRO_API_KEY` in `.env`. For another service, write a new one from its API docs. |
| `transcribe.py` | faster-whisper word timings → `transcript/words.json`, plus the script diff. |
| `make_shotlist.py` | `beats.json` → frame-snapped `shotlist.json`. |
| `strips.py` | `strips.py out.jpg file:start:end[:label] ...`: rows of 8 labelled frames per window. |
| `review_sheet.py` | `[--from N --to N] [--video file]`: review sheets (frame, line, must-show, pick) + `review_todo.json` for the reviewer subagent. |
| `cut_picks.py` | `picks.json` → cut clips, stills, `sources.csv`, `output/picks_check.jpg`. Needs `clips/_search/<id>_cuts.txt` (scene-detect times) beside each `<id>_hq.mp4`. |
| `map_zoom.py` | `map_zoom.py out.mp4 frames lat lon z_start z_end [label]`: EOX Sentinel-2 zoom from space with a pin and on-screen credit. |
| `parallax.py` | `parallax.py img out.mp4 --move push|pull|pan_left|pan_right|rise|orbit --seconds S`: 2.5D move. Downloads the Small depth model (~100 MB) to `scripts/models/` on first use. Needs `opencv-python-headless` and `onnxruntime`. |
| `build.py` | `--upto SECONDS`, `--only N,N`, `--out`: per-shot segments, blurred-fill framing for 4:3 archive, typed-on captions (with counting numbers), name cards, flashes, card effects, voice levelling, concat, film texture pass. |
| `part.py` | `part.py <entry> [--only N,N] [--no-up]`: builds one list entry from `transcript/proposals/<entry>.json` into `parts/<entry>/` and `output/part_<entry>.mp4`, with review sheets and the repeat check. |
| `final.py` | `[--check]`: joins the opening and all parts listed in `transcript/parts.json`, checks every frame count, writes `sources.csv`, `output/credits.txt`, `output/video_final.mp4` and a preview. |
| `check_final.py` | Length, loudness, black gaps and shots that sit still, measured on the full-quality file. |
| `check_repeats.py` | `--from N --to N`: flags the same image used twice. |
| `upscale.py` | `image IN OUT` / `clip IN OUT`: Real-ESRGAN x4 (ONNX) sharpening. Model path is in the file's header; see `references/setup.md`. |
| `presets.py` | Evidence cards and overlays, called by `build.py` (plan keys `card`, `over`, `color`). Needs `opencv-python-headless` for the circle. See `references/presets.md`. |
| `retime.py` | Closes one-frame timestamp gaps after the join without re-encoding, so the picture stays on the voice. |
| `finish.sh` | Copy it to the video's folder: join, retime, checks, music and preview in one go. |
| `grids.py`, `sheets.py` | 16 stamped frames per source; an entry's review sheets on one picture. |
| `transcribe_chunk.py`, `join_voice.py` | Time voice parts in parallel, then join them and fill in skipped headings. |
| `lock_music.py` | Copies the channel's six locked tracks into the video and writes `music/cues.json`; `--check` verifies them. |
| `music.py` | Lays the tracks in `music/cues.json` under the voice and copies the picture untouched to `output/video_final_music.mp4`. Run it after `final.py`. |
| `publish.py` | `login`, `check`, `run VIDEO --title "..."`: Drive upload that resumes, link sharing, link in the topic sheet. |
| `gnews.py` | Google News Archive: finds and downloads old newspaper pages. Skip newspapers if nothing turns up quickly. |
| `fx.py` | Card effects that `build.py` calls: `photo_card`, `headline`, `paper`, `dust_loop`; `ensure_fonts()` saves Baskerville Bold / Bold Italic out of the Mac's .ttc (needs `fonttools`). Backgrounds and fonts are generated once into `images/fx/`. |
