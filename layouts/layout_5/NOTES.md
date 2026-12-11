# Layout 5: Labelled showcase

**Status:** ✅ final · **Code:** `gtc/showcase.py` · **layout type:** `showcase`
**Preview video(s)** (in this folder): `showcase_fit.mp4`.

## What it looks like
- Full-screen crop centred on the character, small bold title at the top.
- **Labels beside the body**: a yellow dot, the part in yellow ("TOP"), the item in white ("BLACK RACERBACK TANK"). Each pops in when the narrator says it and stays, so the end shows the whole breakdown (screenshot / save).
- Long items shrink to fit 2 lines, never lose words.

## Sound
Our narrator reads the labels; the game drops to 30 % while the narrator talks (user asked for quieter game sound). Music can go on top in the app.

## Use it for
Tattoos per body part, outfit breakdowns, car mods, loadouts, build stats.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="Summer fit breakdown in GTA 6 👟", case_no=n, start=a, end=b,
               layout={"type": "showcase", "intro": "Here's the full summer fit in GTA 6.",
                       "labels": [{"part": "Top", "item": "Black racerback tank", "y": 0.50, "side": "right"},
                                  {"part": "Shoes", "item": "White sneakers", "y": 0.90, "side": "left"}],
                       "outro": "Save it for your next look."})
```
`y` = where the body part is on screen (0–1); `side` = which side the text goes. Describe only what's visible; no invented store names.

## Reference
trendsettinqs "BEST TATTOO SHOPS IN GTA 6" (DgdxKtsvncl): 95.6K likes, 35.1K shares.

## Decisions
- Game sound drops to 30 % under the narrator (user, 9 Dec).
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
