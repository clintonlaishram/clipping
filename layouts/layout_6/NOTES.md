# Layout 6: Voice-led story guide

**Status:** ✅ final · **Code:** `gtc/story.py` · **layout type:** `story`
**Preview video(s)** (in this folder): `story_drive.mp4`.

## What it looks like
- A big **4:5 gameplay window** between black bands. **No title**, no logo.
- **1–3 word captions** in white bold with a black outline, centred on the gameplay. Captions read as phrases (never end on "the", "in", "and"; up to 4 words only to keep a phrase together).
- Ends on a **question** that loops straight back into the hook.

## Sound
Our narrator tells it like a friend sharing a secret; the game drops to 30 % under the voice.

## Use it for
"How to get X" with steps and a payoff: watches, secret cars, money spots, routes.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="The best drive in GTA 6 🌴", case_no=n, start=a, end=b,
               layout={"type": "story", "script": "payoff first… the steps… ending on a question?"})
```
Optional: `handle` (small text in the bottom band). Script ~30 s, payoff in the first 3 s, a question at the end.

## Reference
helloogaming "$1.2 million diamond Patek Philippe" (DgYBq_fDtTF): 332K likes, 154K shares.

## Decisions
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
