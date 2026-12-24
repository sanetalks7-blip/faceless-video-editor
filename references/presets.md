# Evidence presets (cards and overlays)

Built 2026-12-23 from a study of a Whalers documentary, in our own design (dark ice, team-colour glow, Baskerville + DIN). Picture: `examples/evidence_presets.jpg`. Code: `scripts/presets.py`.

**User's rule (2026-12-23): use them when the line needs one, not by habit.** Real footage and photos still carry the video. A preset earns its place when the line holds a date, a number, a quote, a document or an introduction, or when the only footage is soft. No fitting line: no preset.

## Which one, when
| The line has | Preset | Notes |
|---|---|---|
| a big number (penalty minutes, fine, attendance) | card `led` | counts up; the 1-2 biggest numbers of an entry |
| a number while good footage runs | over `led` | small board, lower left |
| a final score | card `score` | |
| an exact date | over `ticket`, or card `ticket` when no footage fits | `"side": "left"` if it covers a face |
| who is who in an old or wide shot | over `circle` | ring follows the player and flags the name; first time he appears in a scrum |
| words somebody really said | card `quote` | words light up on the voice; give it a pick (clip or photo of the speaker) when there is one |
| a new person, or a small or soft photo | card `facts` | needs a pick; photo or moving clip in a frame, 1-3 short facts |
| arrest, ban, trade, court | card `news` | needs a real scan; `box` = headline lines as fractions of the picture |
| sums of money that add up or compare | card `ledger` | now and then |
| career or season stats (2-5 rows) | card `table` | now and then |

## Limits
- All full-screen graphics together about 30%, never over 35% of an entry (`part.py` prints the share and warns).
- Never two evidence cards in a row, and not the same type twice within about a minute. Put footage between them.
- Shots around them 3-3.5 s. Soft old footage at most 2-3 s, followed by a sharp photo or a card.
- One look per video: neon (video 4) and these cards don't mix. Only the team colour changes, by plan key `"color": [r, g, b]`.
- Only facts the voice says or a source proves: real quotes, real scans, correct weekday. Never invent a headline or a date detail.
- No plain two-word title cards.
- Death and illness lines: a quiet photo, no LED board.

## Plan format (beat `fx`)
```json
"color": [206, 17, 38],
"fx": {"card": {"type": "led", "num": "3,300", "label": "penalty minutes", "top": "Bob Probert, career", "foot": "Fifth all-time"}}
"fx": {"card": {"type": "score", "home": ["EDMONTON", 8], "away": ["DETROIT", 4], "top": "Game 5 · May 1988", "foot": "Detroit is out"}}
"fx": {"card": {"type": "ticket", "date": "February 4, 1994", "day": "Friday", "place": "Detroit"}}
"fx": {"card": {"type": "quote", "text": "exact words", "by": "Tie Domi"}}
"fx": {"card": {"type": "facts", "kicker": "The coach", "name": "Jacques Demers", "lines": ["Detroit Red Wings"], "side": "left"}}
"fx": {"card": {"type": "news", "box": [[0.03, 0.20, 0.80, 0.52]], "source": "Battle Creek Enquirer", "date": "Aug. 4, 1994", "at": 0.5}}
"fx": {"card": {"type": "ledger", "title": "The habit", "rows": [["One ounce, every week", "$800"], ["One year", "$42,000"]], "at": [0.3, 4.3]}}
"fx": {"card": {"type": "table", "kicker": "Bob Probert", "title": "The 1987-88 season", "rows": [["Goals", "29"], ["Penalty minutes", "398"]], "hi": 1}}
"fx": {"over": {"type": "led", "num": "398", "label": "Penalty minutes, 1987-88"}}
"fx": {"over": {"type": "ticket", "date": "February 4, 1994", "day": "Friday", "place": "Detroit", "side": "left"}}
"fx": {"over": {"type": "circle", "at": 0.35, "xy": [0.648, 0.47], "r": 0.21, "name": "Bob Probert", "sub": "No. 24"}}
```
- `at` = second inside the shot when it appears (rows: one per row). Match it to the spoken word.
- `led`, `score`, `ticket`, `ledger`, `table` need no `pick`. `news` and `facts` do.
- `circle`: `xy` is where the player is in the finished 1920x1080 frame at `at` (after the crop), `r` a fraction of the height. Read it off a frame, then look at the start, middle and end of the shot: fast camera moves or a pile of bodies can pull the ring off him. `"still": true` stops the following.
- Leave out the beat's `text` on these shots; cards ignore it, overlays would double it.
- Too short to read: `build.py` warns (led 1.8 s, score and facts 2.2 s, quote 2 s, table 3 s).
