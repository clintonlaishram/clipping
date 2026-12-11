# Layout 11: Clean window (silent, for trending music)

**Status:** ✅ final · **Code:** `gtc/clean.py` · **layout type:** `clean`
**Preview video(s)** (in this folder): `clean_drive.mp4` (the same drive as Layout 6, to compare).

## What it looks like
- Layout 6's frame: a big **4:5 gameplay window** between black bands, centred on the player.
- **No text at all.** The post's own caption carries the words.

## Sound
**Silent**: no game sound, no narrator. Add a trending song in the Instagram app on upload (on YouTube/Facebook only music we're allowed to use).

## Use it for
Drives, walks, sunsets, vibes.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="the best drive in GTA 6", case_no=n, start=a, end=b,
               layout={"type": "clean"})
```

## Reference
Layout 6 without voice and captions (user, 9 Dec).

## Decisions
- No text, no sound (user's choice, 9 Dec).
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
