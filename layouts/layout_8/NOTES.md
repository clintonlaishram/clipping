# Layout 8: Glitch guide + pixel censor

**Status:** ✅ final · **Code:** `gtc/glitch.py` · **layout type:** `glitch`
**Preview video(s)** (in this folder): `glitch_demo.mp4` + `glitch_demo_check_sheet.jpg`. The demo uses a clothed back-view clip; the mosaic over her torso only shows how the censor looks and moves.

## What it looks like
- A 4:5 gameplay window on a **blurred, darker copy** of the same video (no black bands).
- **2-line title**: line 1 yellow, line 2 pink ("DO NOT TRY THIS | WITH LUCIA"). Our badge at the bottom.
- 1–2 word captions (yellow / cyan) timed to the narrator.
- **Heavy pixel mosaic** on the boxes you mark, fixed or following her; applied to the source frame first, so the blurred fill is censored too.

## Sound
Our narrator (talks about the glitch steps, not her body); the game drops to 30 % under the voice.

## Use it for
**Only when necessary** (user, 9 Dec): clips that really need the censor, i.e. the Lucia topless glitch videos. Never a default pick.

## Platforms
**YouTube first.** Instagram only after the account limit lifts (censored nudity = less reach).

## How to render
```python
render_branded(src, out, heading="Do not try this | with Lucia", case_no=n, start=a, end=b,
               layout={"type": "glitch", "script": "the glitch steps…",
                       "censor": [{"from": 2.0, "to": 6.5, "box": [x, y, w, h]},                 # fixed
                                  {"from": 8, "to": 14, "keys": [[8, x, y, w, h], [14, x, y, w, h]]}]})  # follows
from gtc.glitch import check_sheet
check_sheet(out, out.with_name("check_sheet.jpg"))        # LOOK AT EVERY FRAME before posting
```
Boxes are fractions (0–1) of the **source** frame, times in seconds from the clip start, +15 % padding.

## Reference
gta6ixgoat "Lucia Outfit Glitch in GTA 6!" (DgKbKd4s57c).

## Decisions
- The line (agreed 9 Dec): bikini, swimwear and back views are OK; a front topless view only with the heavy mosaic on **every** frame; never bottomless or fully naked; skip sexual scenes.
- Source channel noted for later: StumpyGTA (@StumpyisLIVE), "topless" videos only (see the notes doc).
- Final 9 Dec, **use only when necessary**.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
