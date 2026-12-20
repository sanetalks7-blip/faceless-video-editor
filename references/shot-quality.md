# Shot quality: every shot shows what the line says

Written 2026-12-19 after the user rejected video 2's intro twice. Stand-ins and topic-only matches got through:
- strangers with a stroller for "one Friday at noon";
- a Flyers celebration for "drinking every day" (no one drinking);
- 288p clips.

The user can't watch every clip, so these steps are the check. Apply them in every real-footage niche.

## 1. Must-show, written before any search

Every beat in `beats.json` gets a `must` object:

```json
"must": {"subject": "Bernie Parent", "action": "drinking / holding a drink", "fallback": "photo card of Parent"}
```

- **subject**: the person, team, place or object the sentence is about. Read the paragraph, not just the line: in a paragraph about player X, X is the subject even when the line doesn't name him. Use "players of the era" only for lines that are truly general.
- **action**: the concrete thing a viewer should see. Take the verb or noun that carries the line: drinking, cigars, taxi, police, TV station, crying kids, injury, trade, court, hospital. If the line is abstract ("everybody knew it"), write the image that proves it (teammates laughing together in the dressing room).
- **fallback**: what to use if nothing real exists. Usually a photo card of the subject. Never a stranger.

Ranking for picks (take the highest that exists):
1. The subject doing the action (Parent with a beer).
2. The action by people of the same era and sport (70s players drinking in a dressing room).
3. The subject alone, on a photo card or a slow move (Parent portrait).
4. A card (text) — at most one full-screen text card per 30 s.

General lines vs named lines:
- A line about everyone ("the best players were drinking") may use other people of the era doing the exact action (rank 2). Here the action matters more than having the right team or era.
- A line about a named person (or in that person's paragraph) shows that person, always. No era stand-ins there.

Match the line's key noun literally when it is concrete. "His name… millions say it every morning" → his name on a sign or shop (the Tim Horton Drive-In sign), not a street crowd. "at home" → the subject at his house, "police" → police, "TV" → a TV set or studio.

Never use:
- anonymous people who aren't the subject (home movies of strangers, generic street crowds) for a named person's line;
- footage of a different action just because it has the right team or era (a goal celebration for "drinking").

## 2. Packs, built before picking

**Player pack**, one per subject:
- 15–30 real items: official team and league tributes, Hall of Fame videos, old TV news reports, documentaries, Wikipedia/Commons photos, the subject's own interviews.
- Prefer official tributes in 1080p. They hold clean archive photos, family film and dressing-room footage.
- Write `transcript/packs.json`: for each item, source key, time, kind, and **tags** for what it shows (drinking, smoking, family, home, injury, celebration, trophy, interview-old, interview-today, portrait, game, fight, court, hospital, newspaper).

**Theme pack**: the video's recurring action (in a drinking video, real players drinking).
- Search the action directly, in the archive's words: "champagne Stanley Cup dressing room 1974", "beer locker room 1970s hockey", "drinking from the Stanley Cup", team-specific celebration films, old TV reports on the subject ("hockey alcohol 1970s CBC"), French searches for Quebec players.
- Tag every moment that shows a drink, bottle, glass, can, bar or party.

Picking is then matching each beat's `must` to tags. If no tag matches, use the fallback. Don't search mid-pick for "anything that fits."

## 3. Source quality gate

- **Judge the frame the viewer sees, not the clip.** After cutting, look at the in-point and mid frame of every shot. If the subject isn't visible there (Parent out of frame, only his kid showing), move the in-point until he is. A clip that contains the right moment somewhere is not a pass.

- 720p or better. Below that only for a one-of-a-kind moment of the subject (the actual goal, the actual injury). Name it in the picks table.
- No watermarks, burned-in subtitles or timecode.
- No footage taken from other faceless channels (they show as burned subtitles, Getty marks, slick motion graphics).
- No slowed clip below 0.7x. Use a still with a move instead.
- Crop channel logos (`logo_crop`; clips only, use the `photo_move` box for stills). Check every crop on a frame.
- Never the same image twice, and no clip moment reused in another part (added 2026-12-20).

## 4. Independent review before rendering

Run `scripts/review_sheet.py`. It writes `output/review/sheet_NN.jpg` (12 shots a sheet: frame, shot number, the line, must-show) and `output/review/review_todo.json`.

Then start **one reviewer subagent** with fresh context. Give it:
- the sheet paths and `review_todo.json`;
- the rubric below;
- not your reasoning about why you chose each shot.

Ask it to return JSON `{n: {"score": 0|1|2, "why": "..."}}`.
- **2**: the frame shows the must-show subject doing the action, or (for a general line) exactly the image named.
- **1**: right subject or era, but the action is missing or weak.
- **0**: a stand-in, the wrong person, the wrong action, low quality, or a watermark.

Cards are scored on whether a card is the right choice there (no fitting real image exists, and no other card within 30 s).

Re-pick every shot under 2 from the packs. Where no match exists, use the fallback. Run the review again on the changed shots.

## 5. Reference standard (approved 2026-12-19)

Video 2's intro (`videos/02-always-drunk-70s/output/intro.mp4`, 87 s, 33 shots) is the edit the user approved as "exactly how we should edit our videos". Its review sheets are in `references/examples/approved_intro_sheet_01–03.jpg`. Compare new sheets against them. Lines and what fixed them:

| Line | Rejected | Approved |
|---|---|---|
| "drinking every day" | Flyers goal celebration | player drinking from a can in a dressing room (NFB *Overtime*) |
| "before practice" | empty rink | player drinking in the dressing room |
| "after games, on the road" | worn-out player, no drink | players with beers at a bar table |
| "and at home" | frame showed only a kid | Parent with his kids, in-point moved so he is visible |
| "almost everybody knew it" | one player alone | teammates piled together |
| "millions say it every morning" | stranger's back on a street | Tim Horton Drive-In sign with his name |
| "number one" | unrecognisable B&W game film | clear Horton #7 photo, slow push (clip would need 0.46x) |

The approved intro's shape:
- about one shot every 2.6 s;
- real footage first;
- real photos with slow moves where footage is weak;
- photo cards of the actual players (McKenny, Horton);
- only 3 full-screen text cards in 87 s (paper card, title, Subscribe), none within 30 s of each other.

The reviewer subagent is not always right: it called the HBO film of Fred Shero a stock clip, and judged animated text from a mid-typing frame. Check a 0 against the source before re-picking, and say which scores you overruled and why.

## 6. What the user sees

The review sheets go to the user with the picks table. Each frame is shown with its line and score, so they can scan in two minutes instead of watching the whole video. Say plainly which shots are fallbacks and why: no real image of that action exists, or only Getty/AP has it.
