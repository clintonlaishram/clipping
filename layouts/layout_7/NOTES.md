# Layout 7: Music-only numbered list

**Status:** ✅ final · **Code:** `gtc/listicle.py` · **layout type:** `listicle`
**Preview video(s)** (in this folder): `list_calm_places.mp4`.

## What it looks like
- A **1080×1080 square** of gameplay in the middle, black above and below.
- Plain **lowercase** text (Helvetica Neue Medium, white with a soft shadow), one line at a time:
  - the title **in the middle of the video** first ("part 1: 3 calm places in gta 6 to just vibe"),
  - then "1. …", "2. …", "3. …" and "part 2 tomorrow?" **just above the video** (user, 9 Dec).

## Sound
**Silent**: no game sound, no narrator. The music is added in the Instagram app on upload.

## Use it for
Top-3 / top-5 lists run as a daily series (free supercars, hidden garages, best spots, best outfits).

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
from gtc import listicle
joined, starts = listicle.join([(clip1, 6, 18), (clip2, 2, 14), (clip3, 26, 38)], work / "joined.mp4")
render_branded(joined, out, heading="3 calm places in GTA 6", case_no=n,
               layout={"type": "listicle", "part": 1, "title": "3 calm places in gta 6 to just vibe",
                       "items": [{"text": "1. emerald springs boardwalk", "at": 4.0},
                                 {"text": "2. the white fence road", "at": starts[1]},
                                 {"text": "3. the highway into vice city", "at": starts[2]}]})
```
Always a series: `part` N ends on "part N+1 tomorrow?".

## Reference
stormtroopin5 "Game of the year." (DgcaQd7tlZv): 44.8K likes, 10.4K shares.

## Decisions
- Title in the middle, list lines just above the video (user, 9 Dec).
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
