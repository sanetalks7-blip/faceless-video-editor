# Media routes

Use only the routes `style-notes.md` lists for the niche. Every route ends the same way: one table (# | line | idea | pick | exact or stand-in | source, or tool and seed), the gaps and weak picks named, and a stop until the user approves.

**Copyright rule for the channel:** take the exact material from wherever it is. A clip from another YouTube channel or a TV/news source is at most 5 seconds; photos, web pages and documents can be used freely. Credit every source in the description (`sources.csv` becomes `output/credits.txt`). Mark clips likely to get a Content ID claim (leagues, TV networks, music, film studios) in the picks table.

**Search in the story's own language.** For a Chinese, Japanese, Russian, French-Canadian or other local story, search that country's news sites, archives and YouTube in its language: most of the real footage is there, not in English results. (Video 1, a Quebec hockey player: the 1971 Radio-Canada special found with "<name> archives Radio-Canada" had his childhood photos, hometown and family house; English searches had none.)

**Media library:** copy every used file (downloaded or generated) with its `sources.csv` row into `~/media-library/` (one folder per kind, index in `library.csv`), and search it first for every new video.

## Route A: real footage, news and documents
For each beat, find the exact thing named.
- **Video:** search YouTube and news, company and archive sources with yt-dlp (search, then look at frames of the best one or two results before cutting). A clip from another channel is at most 5 seconds. Download at the best quality available, at least 720p where it exists. League/broadcaster tribute videos (NHL, Sportsnet and similar) are dense with archive footage of one player: grid them first.
- **Archives:** archive.org (public-domain film, old TV and adverts; download with its own links; its advancedsearch API returns JSON), and the Wayback Machine (https://web.archive.org) for old versions of web pages.
- **Government and public archives:** NASA, the US National Archives, the Library of Congress, and the national archive of the story's country.
- **Company press and media pages** ("press kit", "media library", "newsroom"): official product photos and b-roll.
- **Photos and pages:** the real article, document, company page or photo, screenshotted and cropped to the part that matters. Screenshot pages with Playwright (headless Chromium) at 1920 px wide, close cookie banners first, crop the headline and key paragraph into one image and highlight the sentence the line is about. For free photos: the Wikipedia API (https://en.wikipedia.org/w/api.php: `prop=images` on the article, then `prop=imageinfo&iiprop=url|size|extmetadata` for licence and author; this also works when commons.wikimedia.org is blocked) and the Wikimedia Commons search API (https://api.wikimedia.org/core/v1/commons/search/page); download from upload.wikimedia.org. If Commons search fails, use Openverse (https://api.openverse.org), sparingly: anonymous use gets throttled for hours. Skip NC (non-commercial) licences.
- **Maps:** country borders from Natural Earth (public domain): https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson. Satellite views from EOX Sentinel-2 cloudless tiles (https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg, CC BY 4.0: credit "Sentinel-2 cloudless by EOX" on screen and in the description), good for a zoom from space down to a town (`scripts/map_zoom.py`). NASA Blue Marble (public domain) as a backup for the whole globe.
- **Free stock** (Pixabay, Pexels) only for pure atmosphere, never as a stand-in for a named thing.
- **Period stand-ins:** when the exact thing was never filmed (a player's childhood rink, a night out in 1975), use real period footage from the same place and era (home movies, local archives) and label it a stand-in.

Never in this route: colour grades or filters, CGI or 3D renders, AI images of real people, watermarked stock previews, low-quality or irrelevant clips just to fill time. Check every pick by looking at frames of the actual cut, not the search title. Use a Wikipedia page at most once a minute: it describes the thing, it is not the thing.

## Route B: stock clips and photos
For niches built on stock. Pixabay and Pexels need free keys that the user puts in `.env`. Search with the line's idea, not its nouns; take real filmed clips at 1080p or better; check the media library so no clip repeats across videos. Never CGI renders, never stock passed off as a named real thing.

## Route C: AI images
**C1. Pick the tool: you recommend, the user judges by eye.**
1. Ask only: is the look in `style-notes.md` the one they want, or their own twist? Budget per video (free / about $5 / about $20 / more)? Do they already pay for an AI tool? Does the same character or person appear across many shots (needs reference-image or character consistency)?
2. Check the computer (graphics card and its memory on Windows/Linux; chip and memory on a Mac). A local generator is an option only with an NVIDIA card with 8 GB+ or Apple Silicon with 16 GB+. If it qualifies, say plainly: free per image after a one-time 10–20 GB download, slower than online (often 20–60 s an image on a Mac, a few seconds on a strong NVIDIA card; you will time it), worth it for many videos or a style add-on (LoRA) later. Never push it.
3. Search the web now for current image tools that fit the look, budget and consistency need, with API prices and commercial-use terms (they change every few months; never rely on memory). Choose 2–3 candidates with an API, plus the local generator if wanted. If the best match has no API (Midjourney, for example), say so before testing: the user would generate those by hand from your prompts.
4. Bake-off: one fixed style block from `style-notes.md` (art style, lighting, colours, lens or angle, mood, what to avoid) and three test prompts from scenes like the competitor's. Each candidate makes those three images with the same style block. Show one sheet: each candidate's row next to the matching competitor frames, with cost and time per image. Keep the test under about $1. The user picks the row that looks most like the competitor.
5. Lock it in `style-notes.md`: tool, model and version, image size, settings, style block, negative prompt if the tool takes one, seed range.

**C2. Online tool.** The user creates the account and puts the key in `.env`. Read the API docs, write `scripts/gen_image.py`, generate one image to prove it works, then go to C4.

**C3. Local generator.** Held to the same bake-off; used only if the user picked its row.
1. Engine installed once into `~/ai-image/`: stable-diffusion.cpp (small, fast, Mac build, server mode) or ComfyUI (most flexible, has an API). Prefer stable-diffusion.cpp unless the model needs ComfyUI.
2. Model files into `~/ai-image/models/`: the image model (GGUF, highest quantisation that fits memory), its text encoder and its VAE. Check the licence allows commercial use and say so in one line; skip models that don't.
3. Time one image at the final size and say how long the whole video will take. If more than a few hours, say so and offer the online route.
4. Run it as a local server (sd-server, or ComfyUI's API on 127.0.0.1); `scripts/gen_image.py` talks to it like an online API.
5. If a style must hold across many videos and the bake-off shows a gap, offer a LoRA later (20–50 example images). Not in the first video.

**C4. Generate.**
- One prompt per beat: style block + what to show + composition (wide, close-up, over-the-shoulder), 16:9 at 1920x1080 or the nearest size, upscaled if smaller.
- Before generating, show the count and total cost (or total time if local) and wait for a yes.
- Log every image in `sources.csv`: tool, model, prompt, seed, size.
- Check every image at full size for broken hands and faces, garbled text, wrong era or objects, and drift from the others; redo bad ones with a new seed or fixed prompt. If more than about one in four needs redoing, the tool is wrong for this look: say so and switch to the bake-off runner-up.
- Keep characters consistent with the tool's reference-image feature, or the same detailed description and seed family.
- Never realistic images of real people, or images that pass as photos of real events: AI is illustration, never evidence. If images look realistic, remind the user to tick YouTube's altered or synthetic content label.

## Route D: AI video
Make the still first (route C), then animate it with an image-to-video tool chosen like C1 (web search, 2–3 candidates, a bake-off of 2 clips each, the user picks by eye). Short motion prompts ("slow push in, smoke drifting"), 5–10 s clips. The most expensive route: agree a budget per video, animate only the key shots (hook and big moments), give the others camera moves. Check every clip for morphing faces, hands and objects. Show the total cost first and wait for a yes. Same safety rules as route C.

## Route E: animation and motion graphics
Build them in code. Take colours, fonts and motion from `style-notes.md`, make a small set of reusable pieces (number counter, bar chart, timeline, map with pins, quote card, name card, stat table) and fill them per beat. Every number on screen is in the script.

## Route F: screen recordings and gameplay
Websites: record with Playwright (scrolling, clicking) at 1920x1080. Apps and games: ask the user to record them (OBS or the built-in screen recorder) into `clips/`. Other people's gameplay: yt-dlp, at most 5 seconds, credited. Zoom into the part that matters; blur emails, passwords and personal details.
