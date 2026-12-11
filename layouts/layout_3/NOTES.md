# Layout 3: Guide card + voice captions

**Status:** ✅ final · **Code:** `gtc/guide.py` · **layout type:** `guide`
**Preview video(s)** (in this folder): `guide_springs.mp4`.

## What it looks like
- The first 1.5 s full screen (the hook), then the **card**: black page, bold title with **one key word in cyan** (mark it `*like this*`), a big 4:3 gameplay window, our badge under it.
- **Our narrator's subtitles** in white on a pink box at the bottom of the window.

## Sound
Our narrator (macOS voice, timed with Whisper); game sound ducked under the voice.

## Use it for
Step-by-step guides: outfits, stores, unlocks, "how to get X".

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="The most *peaceful* spot in GTA 6 🌴", case_no=n, start=a, end=b,
               layout={"type": "guide", "script": "narration text…"})   # optional: highlight, hook
```

## Reference
maverickgaming_yt "GTA 6 SECRET MERMAID OUTFIT" (DgkZhL4RuuK).

## Decisions
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
