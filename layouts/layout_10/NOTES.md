# Layout 10: Chaos square

**Status:** ✅ final · **Code:** `gtc/chaos.py` · **layout type:** `chaos`
**Preview video(s)** (in this folder): `chaos_water.mp4` (sample: GamerXPAT "Pushing NPCs into Water (All Animations)", youtu.be/3Gf5PimkSak, first minute).

## What it looks like
- A **1080×1080 square** of gameplay between black bands, centred on the player.
- An optional **hook line** in bold white just above the video ("nobody is safe near the water 💀").
- **Nothing on the video** (user, 9 Dec: no badge pill, no HUD pixel block). The game's own HUD stays as it is.
- A quick **zoom punch** on the throw (`punch_at`).

**Wide option (user, 10 Dec):** `aspect: "wide"` shows the whole 16:9 frame across the middle (1080×608) with the hook above. Use it for NPC / crowd videos so the people are seen; the square stays the default.

## Sound
Game sound kept (chaos = game sound); music can go on top in the app.

## Use it for
Messing with NPCs: carry & throw into the ocean, pushes off the pier, pranks.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="#gta6", case_no=n, start=a, end=b,
               layout={"type": "chaos", "hook": "nobody is safe near the water 💀", "punch_at": 34.3})
```
`punch_at` = seconds from the clip start. End the clip right after the big throw/splash (like the reference). Optional per reel: `badge: True`, `hide: [[x, y, w, h]]`.
Framing tip: show the carry from the side or front-wide, not stuck on her backside (suggestive framing gets less reach).

## Reference
byrd1988ofc carry-and-throw reel (DgfGhRGB70i): 1,198 likes, **1,760 shares**.

## Decisions
- No badge pill, no HUD block (user, 9 Dec).
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
