# Layout 4: Fast find

**Status:** ✅ final · **Code:** `gtc/fastfind.py` · **layout type:** `fastfind`
**Preview video(s)** (in this folder): `fastfind_springs.mp4` (note: the Munoa sample shows the creator's @Munoacozy watermark; real posts need clean footage or credit).

## What it looks like
- Full-screen crop centred on the player.
- **2-line hook title** at the top: line 1 white, line 2 pink (split with `|`, e.g. "This hidden spring | in GTA 6 is unreal"; "GTA 6" is never split).
- **One big key word at a time** (yellow / cyan), timed to the narrator; small words like "the", "you" are skipped.
- **📍 Location card** (yellow place name + white area line) slides in for the last 6 s.

## Sound
Our narrator for ~30 s; game sound ducked under it.

## Use it for
Secrets, easter eggs, hidden items, free cars: anything with a spot on the map.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="This hidden spring | in GTA 6 is unreal", case_no=n, start=a, end=b,
               layout={"type": "fastfind", "script": "narration…",
                       "location": {"name": "Emerald Springs", "area": "Leonida · GTA 6"}})   # optional location.at
```
Write the script long enough to fill ~30 s of the clip. Only real places, never invented GTA 6 facts.

## Reference
clippin_art dead-whale reel (DgQw9sTCEAe): 39K likes, 36.7K shares.

## Decisions
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
