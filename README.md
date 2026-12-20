# Faceless video editor

A Claude Code skill that makes long-form faceless YouTube videos. It studies a niche, times or makes the voiceover, plans each shot from its line, finds real footage and photos, and builds a 1920x1080, 30 fps video in code.

## Install

Clone or copy this folder to `~/.claude/skills/faceless-video-editor`, then start a new Claude Code session and say "let's make the next video".

## What you need

- ffmpeg, yt-dlp, Node 22+, Python 3.11+ and the Python packages in `references/setup.md`. The skill checks for these.
- macOS for the on-screen text: it uses the Mac's Baskerville font.
- For voiceovers, a Lumenon (GenAI Pro) key in the video project's own `.env` file: `GENAIPRO_API_KEY=...`. Never put keys in this folder.
- For sharpening old footage, the Real-ESRGAN model described in `references/setup.md` (optional).

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The workflow Claude follows |
| `references/shot-quality.md` | How every shot is chosen and checked |
| `references/agent-brief.md` | Plan format for building a long video in parts |
| `references/media-routes.md` | Where footage and pictures come from |
| `references/music.md` | Music sources, levels and credits |
| `references/delivery.md` | Google Drive and topic sheet steps |
| `references/lessons.md` | What went wrong before, and the fix |
| `references/setup.md` | Tools and the Premiere connector |
| `scripts/` | Voice, timing, cutting, effects, building, checking and music |

`references/topic-sheets.md` holds the owner's private spreadsheet link, so git ignores it.

The pictures in `references/examples/` are review sheets with small frames of other people's footage. Remove them before making this repo public.
