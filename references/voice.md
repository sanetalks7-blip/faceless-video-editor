# Voice artist

**Penalty Box Files (NHL): always use Mike.** Used for videos 2, 3 and 4; the user asked for it to be recorded here (2026-12-24). Don't list other voices or ask again. Change it only when the user says so, then update this file.

| Setting | Value |
|---|---|
| Name | Mike - Animation, Explainers & Gaming |
| Service | GenAI Pro (Lumenon), ElevenLabs voice |
| voice_id | `cBTYF7NiJbR8Bvmdeuse` |
| Model | `multilingual_v2` |
| Stability / similarity / style / speed | 0.75 / 0.5 / 0 / 1.0, speaker boost on (the script's defaults) |
| Cost | about 1 credit per character |
| Raw level | about -23 to -24 LUFS; the build raises it to about -14 |

```bash
python3 scripts/voiceover.py quote
python3 scripts/voiceover.py make --voice-id cBTYF7NiJbR8Bvmdeuse --yes
```

- The voice is settled, the spending is not: show the character count and credit cost and wait for a yes before `make`.
- Before sending audio, check that every part's JSON has this `voice_id` (an old parts folder once sent the wrong voice).
- Another channel or niche: ask which voice, then add it here as its own section.

Older voices, not used now: Wade - Warm Documentary Narrator (`7vpHuImRrAohCnXor07P`, video 1) and the cloned "NHL Voice" (replaced by Mike during video 2).
