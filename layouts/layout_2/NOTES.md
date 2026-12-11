# Layout 2: Full-screen aesthetic

**Status:** ✅ final · **Code:** `gtc/aesthetic.py` · **layout type:** `aesthetic`
**Preview video(s)** (in this folder): `aesthetic_drive.mp4`, `aesthetic_springs.mp4`.

## What it looks like
- Full-screen 9:16 crop **centred on the player** (Claude finds the character once per clip, cached).
- **One small elegant title** at the top (Didot Italic), e.g. "Lucia in GTA 6 🎀". Nothing else on screen.

## Sound
Game sound quiet (35 %) as ambience; the trending song is added in the Instagram app.

## Use it for
Vibes, beach, fashion, swimwear, "looks like real life" walks.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="Lucia in GTA 6 🎀", case_no=n, start=a, end=b,
               layout={"type": "aesthetic"})                   # optional: subject_x 0-1, audio_gain
```

## Reference
eubrunoandrad "Ela de Porsche rosa" (DgFkctlsoY_): 70K likes, 11.9K shares.

## Decisions
- Rendered in 1080p (user approved the quality; ~4× faster than 4K).
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
