# Background music

## Where to get it
- Lumenon (GenAI Pro) has no music library (its whole site was checked on 2026-12-20): only voices, speech-to-text, images and video.
- **Incompetech** (Kevin MacLeod): free for monetized videos with credit (CC BY 4.0). `https://incompetech.com/music/royalty-free/pieces.json` lists every track's bpm, length, feel and instruments, so filter there first. Files: `https://incompetech.com/music/royalty-free/mp3-royaltyfree/<filename>`. `Lost Time.mp3` failed to download.
- YouTube Audio Library needs the user's sign-in.

## LOCKED (user, 2026-12-23, again 2026-12-24)
Every Penalty Box Files video uses these six tracks, all Kevin MacLeod. Never offer others, never change the music for variety. Only the user can change this.

| key | track | used for |
|---|---|---|
| `long_note` | Long Note Four | intro and the last entry (main bed) |
| `docks_sax`, `docks_piano` | Night on the Docks, sax and piano | party and drinking stories |
| `wounded` | Wounded | injuries, downfalls |
| `cryptic` | Cryptic Sorrow | the darkest entry in the middle |
| `at_rest` | At Rest | deaths, getting sober, the outro |

- The exact files are in the skill: `assets/music/`. Don't download them again: the site now serves different encodes of three of them.
- `python3 scripts/lock_music.py` copies them into the video and writes `music/cues.json` from the parts, in the order of videos 3 and 4. Swap keys between entries if a story's mood asks for it.
- `music.py` stops if any other file is used. For another channel only, put `"unlocked": "<why>"` in its `cues.json`.

## Taste so far (NHL dark-side list, 2026-12-20)
The user wants very slow and quiet. Approved mix: Long Note Four (main, no beat), Night on the Docks, sax and piano versions (lighter drinking and party stories), At Rest (getting sober, deaths, closing).

## Levels
- Music at about -33 LUFS under a stereo voice at about -14.2 LUFS (about 19 dB apart). Level each cue separately, with 2.5 s in and 3 s out, overlapping at the end of a line.
- Turning a mono voice into two equal channels raises the loudness by 3 dB. `music.py` scales the voice by 0.76 for this.
- The music bed must not drop out for more than about 2 s or jump above -27 dB; `music.py` prints both.

## music/cues.json
```json
{"level": -33,
 "tracks": {"main": {"file": "music/options/Long Note Four.mp3", "skip": 20, "tail": 10},
            "sad":  {"file": "music/options/At Rest.mp3", "skip": 0, "tail": 8}},
 "cues": [[0, "main"], [167.4, "sad"], [189.3, "main"]]}
```
Each cue runs to the next. `skip` and `tail` trim quiet starts and endings. A track carries on from where it last stopped and crossfades when it loops.

## Credit
```
"TITLE" Kevin MacLeod (incompetech.com)
Licensed under Creative Commons: By Attribution 4.0 License
http://creativecommons.org/licenses/by/4.0/
```
