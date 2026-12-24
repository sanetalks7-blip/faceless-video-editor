# Lessons from earlier videos

Video 1 (2026-12-18): Guy Lafleur, 69 s test, NHL career-story niche (reference channel IceFlix), GenAI Pro voice "Wade", finished "Edit here". The user approved every checkpoint and kept loudness at -15.6 LUFS.

## Machine (the user's Mac, Apple Silicon)
- No Homebrew, no uv. Tools live in `~/.local` (node, python 3.12, static ffmpeg 9.1, yt-dlp via pip). System `/usr/bin/python3` is 3.9: use `~/.local/bin/python3`. In tool calls, `export PATH="$HOME/.local/bin:$PATH"` first.
- The shell is zsh: `$var` holding "file 12.5" does not word-split, and unquoted globs like `pts_time.*` in grep patterns fail with "no matches found". Loop over (file, time) pairs in Python, and quote patterns.
- ffmpeg drawtext needs an explicit `fontfile=` (fontconfig has no default config). Fonts that work: `/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf` (captions, the niche's condensed caps), `Arial.ttf` (labels on check sheets).
- Never pass `-ss` when the input is a still image: no frame comes out.

## Voice
- "GenAI Pro" is the Lumenon API (https://lumenon.ai/api), an ElevenLabs reseller. About 1 credit per character. The task response has a `subtitle` field, but it came back empty: no word timings, so transcribe.
- The voices endpoint returns noisy results; filter by locale. English documentary narrators: Wade (7vpHuImRrAohCnXor07P, warm, American, chosen for video 1 only; the current voice is in `voice.md`), Alan, Theo, Larry, Average Joe.
- Wade comes in at about -28 LUFS with bass-heavy peaks. Gain plus a -1 dBTP limiter tops out near -15.6 LUFS; loudnorm and compressor chains reached only -15 to -16.6. Report the level and let the user choose; they kept -15.6.
- faster-whisper misspells names ("Thurso" heard as "Terceau"): list such names for the user to check by ear.

## Sources
- commons.wikimedia.org (site and API) was unreachable from the user's network; upload.wikimedia.org and en.wikipedia.org worked.
- Openverse throttled after two anonymous calls (a ~15-hour block).
- EOX tile server drops long serial downloads: prefetch the needed tiles 4 at a time with retries (map_zoom.py retries; prefetch by computing the tile set first).
- yt-dlp 403s come and go: update and retry; `-S "res,vcodec:avc1"` gives H.264.
- Broadcaster tributes (Sportsnet, NHL "100 Greatest Players") are dense with one player's archive footage but some are capped at 480p. Radio-Canada archives (French searches) had the childhood material. Stock-house uploads (Huntley Film Archives, "royalty free footage" channels, "Analog Film Stock Preview") carry burned-in watermarks: reject.
- Scene detection (`gt(scene,0.25)`) misses dissolves between archive photos; check with strips before trusting a shot span.
- Competitor scripts contain factual errors; verify trophies, dates and anecdotes before reusing a fact.

## Style (NHL career stories)
- See the project's `style-notes.md`: about 3 s a shot, about 75% real archive footage, 4:3 footage centred over a blurred copy of itself, quick white flashes on some cuts, white condensed caps top-left for dates and places, team-colour name and draft cards, no AI images.
- Archive films often hold a still photo for several seconds: `freezedetect` flags it; give those shots a move (`clip_move` in build.json).

## Card effects (video 1, approved)
- Studied "When Hockey Was Hockey" (NHL WHA listicle, 57 min): about 90% photos shown as printed cards, a hard cut every ~5 s, headline cards, torn paper strips, countdown ranking cards, a number counter, film dust. The user kept the IceFlix footage-first style and took these effects at about one shot in four: photo cards for photos only, headline, paper strips, counter, texture. The ranking card suits listicles only.
- Captions overlap the top of a centred card: when a shot has a caption, the card is smaller and sits lower (`caption=True`).
- In a counting caption, type the text before the number first, then count, then type the rest; otherwise a number at the end never visibly counts.
- To card a photo filmed inside a documentary, take one frame (`at`) and `trim` it to the photo's edges by hand: cropdetect does not find a print's borders.

## Text style (video 1)
- The user found the DIN Condensed captions weak (thin, small, grey under the film texture). Studied Secret Base, LEMMiNO, Magnates Media, Johnny Harris and Epic History TV, mocked up 5 numbered packs on our own shots, and the user locked pack 4: classic documentary serif (Baskerville Bold, title case, thin red rule; italic serif headline; serif name card).
- Showing numbered packs on the video's own frames got a decision in one reply; separate per-element options did not.
- ffmpeg drawtext cannot choose a face inside a .ttc: save single faces with fontTools (`fx.ensure_fonts()`).
- Static ffmpeg has no CA certificates: for https inputs pass `-ca_file /etc/ssl/cert.pem`. yt-dlp `--download-sections` failed the same way; cutting with ffmpeg from `yt-dlp -g` URLs plus `-ca_file` worked.
- In PIL, draw words of one line on the baseline (anchor "ls"), not "lt": "lt" lifts words without ascenders ("was" sat above "real.").

# Video 2 (2026-12-18 to 2026-12-20): 12 NHL legends who drank, 24:04, 474 shots, Penalty Box Files

## What the user asked for
- No repeated images, sharper old footage, quicker editing. Skip newspapers if they take too long.
- After the opening is approved, build everything in parts and don't wait for approval between them.
- Every drinking line shows drinking; every named line shows that person. Best finds were in team documentaries: a real Flyers party with a beer in hand beat a generic bar scene.
- Music comes last, as its own layer: very slow.
- Pulling a voice from an old `script/parts/` folder once sent the wrong voice: check the voice ID of each part before sending.

## What went wrong, and the fix
- `--upto` past the next shot's start pulled in a placeholder and made a 3 GB file: end just before the next shot.
- The picture was 0.38 s shorter than the voice because the last plan ended at the last word's time. Use the file's length.
- Old documentaries hold photos still for seconds: run `check_final.py` on the full file and add moves.
- `logo_crop` does nothing on stills; a name caption and a corner logo got through until the sheets were checked.
- A preview over 30 MB can't be sent: about 100 kbps video at 640 wide fits 24 minutes.
- A stray `cat > /dev/null` in a script waited for input forever. Use `ffmpeg -nostdin` in loops and test long commands in pieces.
- In these shells `grep` may be ugrep: use `/usr/bin/grep`, and remember that its exit code 1 just means "no match".

## Be honest about
Stand-ins, unconfirmed faces, photos of the same model rather than the real object, soft 240p footage, script numbers that differ from the period headline, and that you checked frames and levels but did not watch or hear the video.
