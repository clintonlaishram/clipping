# Layout 9: Streamer clip (bubble + card)

**Status:** ✅ final · **Code:** `gtc/edit.py (choose_layout, title_style_for, card_layout, render) · gtc/render.py (_layout_filter)` · **layout type:** `bubble / card (picked automatically)`
**Preview video(s)** (in this folder): `stream_bubble.mp4` (alanzoka, 39 s), `stream_card.mp4` (ZerkaaPlays, an older 17 s moment; new clips are 31–40 s).

## What it looks like
Only **two looks** (user, 9 Dec):
1. **Bubble**: a big bold heading on top, full-screen gameplay, the streamer's facecam in a small box. For gameplay moments with a webcam. No word captions.
2. **Card**: the "Grand Theft Clipper @handle" header with the heading, the gameplay, the streamer's face underneath with big word captions. For reaction moments, and for streams with no webcam (header + gameplay only).

## Sound
The streamer's voice and the game sound, everything kept.

## Use it for
Streamer reaction / gameplay moments found by the bot.

## Platforms
**YouTube · Facebook only, never Instagram.** Plan: 2 streamer clips a day.

## How to render
Rendered by the bot itself (`gtc/edit.py` `render(db, clip_id)`), which picks bubble or card from the clip.
The streamer **finder is off** since 10 Dec (`finder.enabled: false` in config/settings.yaml): the bot still reviews and posts the clips already made. Set it to `true` and restart the bot to make new streamer clips again.

## Reference
The bot's original layout (existing before 9 Dec).

## Decisions
- Bubble + card only, old title-style rotation removed (user, 9 Dec).
- Never on Instagram.

## Rules
- 1080p, 30–40 s moments, loops seamlessly, no end card, no Follow pop-up.
