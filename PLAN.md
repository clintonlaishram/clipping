# GrandTheftClipper — Build Plan

_Researched 26 Nov 2026 · one week after GTA VI's launch (19 Nov 2026)_

---

## 1. What the research found

**Market**
- GTA VI had the biggest game launch in streaming history: a **7.91M peak** of concurrent viewers and **125M hours watched in 24h** (Streams Charts).
- Day-1 top streamers: IShowSpeed (#1, 4.47M hours), TheBurntPeanut, alanzoka, Rubius, IlloJuan, DjMaRiiO, xQc, Kai Cenat, CaseOh, Windah Basudara, Paulinho o Loko, MontanaBlack.
- **Half of the top 10 don't stream in English**: Spanish, Portuguese, Indonesian, Turkish and German streamers.

**What competitors post** (YouTube Shorts search: "gta 6 clips")
- Generic titles: "CRAZY GTA6 CLIPS😎", "GTA 6 funny moments 🤣 #gta #gta6…", "Best GTA 6 Clips (So Far)".
- Single-streamer English clips: "Ishowspeed STEALS INSTANTLY", "Kai Cenat Shoots a Basketball…".
- Lots of near-empty uploads (4–999 views), all with the same caption style, the same hashtag dumps and no brand.
- Big winners are either **ranked/compilation formats** ("Ranking the funniest GTA 6 clips", 401K) or **big-name streamer moments** (Speed, 5M).

**Money**
- **51 paid GTA 6 clipping campaigns** were open (Content Rewards, Clipster), paying **$1–$2 per 1,000 views**, with about $146K of budget left (OpenClip tracker, 26 Nov).
- These campaigns give you permission to clip, plus income from day 1.

**Gaps nobody is filling**
1. **Non-English streamer moments are invisible** to the English and Indian audiences.
2. **No one compares streamers**: everyone clips one streamer at a time.
3. **No brand identity**: every channel looks the same.
4. **No Hindi/Hinglish-first GTA VI clipping** for the Indian audience.

---

## 2. The unique concept

> **GrandTheftClipper — "The Heist Crew that steals the best GTA VI moments from every streamer on Earth."**

### Signature formats (what makes it different)
| # | Format | What it is | Why it's unique |
|---|---|---|---|
| 1 | **🌍 World Heist** | Top moments from non-English streamers (alanzoka, Rubius, IlloJuan, Windah…), **translated** into English + Hindi captions | Nobody clips these for English or Indian viewers. Huge fresh supply, almost no competition |
| 2 | **🎭 Same Moment, 4 Streamers** | Split-screen of 2–4 streamers reacting to the SAME mission, cutscene or event (first shark, 6-star wanted level, the same ending) | Hard to do by hand, so nobody does it. The pipeline matches moments across streams automatically |
| 3 | **⭐ Wanted Level** | Every clip carries our own star-style "spice meter" rating (1–6) | Recognisable brand; people comment "this is 6 stars easy" |
| 4 | **📁 Case Files** | Each clip is numbered "Case #142", with a "Clip Court" verdict on drama clips ("Who was wrong? 👇") | Series feel, drives comments, makes people binge |
| 5 | **📰 Daily Heist Report** | A 60–90s countdown of the day's top 5 streamer moments, posted every night | Ranked formats are the top performers in search |
| 6 | **🇮🇳 Desi Mode** | Hinglish captions and headings; Indian GTA streamers plus Speed and Carry moments for Indian viewers | Underserved and fast-growing market |

### Brand kit (built once, reused on every clip)
- Neon Vice-City-style palette (pink/cyan/orange), our **own** fonts and graphics. Never Rockstar's logo, font or official art (trademark risk).
- Fixed layout: heading bar on top, "Case #" tag, Wanted-Level stars, small `@grandtheftclipper` watermark, end card "Follow for more heists".
- Same handle everywhere: **@grandtheftclipper**.

---

## 3. Phases

Each phase ends with something working you can test. The estimates are build time with me doing the coding.

### Phase 0 — Foundations (Day 1)
**You do:**
- [ ] Create @grandtheftclipper on YouTube, Instagram (Creator account) and a Facebook Page; link Instagram to the Page
- [ ] Create a Telegram bot with @BotFather and a private review group
- [ ] Create a Google Cloud project (YouTube Data API v3) and a Meta Developer app
- [ ] Get a Claude API key
- [ ] Sign up on Content Rewards / Clipster (paid campaigns)

**I build:**
- [ ] Project folder, Python environment, installs: ffmpeg, yt-dlp, whisper.cpp, MediaPipe
- [ ] `.env` for secrets (never committed), config file, SQLite database for clips and posts
- [ ] Brand kit: fonts, colors, stars meter, watermark, end card

✅ **Done when:** one test command renders a sample clip with the brand template.

### Phase 1 — Telegram review bot (Days 2–3)
- [ ] Bot sends a clip video, the 3 check results and the caption to the group
- [ ] Buttons: ✅ Approve / ❌ Reject / ✏️ Edit
- [ ] Commands: `/approve`, `/reject`, `/title`, `/caption`, `/schedule`, `/queue`, `/pause`, `/resume`, `/stats`, `/bleep`, `/unbleep`, `/addword`, `/spicy`, `/safe`
- [ ] Only your Telegram user ID can control it
- [ ] Runs on your Mac (checks Telegram for new messages, no server needed) and auto-starts on boot

✅ **Done when:** you approve a dummy clip from your phone and the database updates.

### Phase 2 — Source finder (Days 4–5)
- [ ] **Watchlist:** top GTA VI streamers (from Streams Charts) with a **permission status** for each: campaign / allowed / unknown / blocked
- [ ] Polls YouTube, Twitch and Kick for new GTA VI streams and VODs every 15–30 minutes
- [ ] Pulls Twitch's top clips of the day (crowd-picked moments)
- [ ] Pulls **open paid campaigns** and puts those streamers first
- [ ] Downloads with yt-dlp: only the needed segments, not 8-hour streams
- [ ] Remembers what has been processed, so nothing is done twice

✅ **Done when:** it lists today's new GTA VI streams automatically.

### Phase 3 — Moment finder (Days 6–8)
- [ ] Whisper transcription with the time of each word (any language) plus **translation** to English and Hindi
- [ ] Signals: audio spikes (screams, laughs), **chat explosions** (from the chat replay), keyword hits
- [ ] Claude ranks the candidate moments: hook strength, payoff, story, and a **Spice / Wanted Level (1–6)**
- [ ] Cut points snap to sentence boundaries (no mid-word cuts)
- [ ] **Moment matcher** for format #2: finds the same mission or event across different streamers' streams

✅ **Done when:** given a stream, it outputs the top 5 timestamped moments with scores.

### Phase 4 — Editing engine (Days 9–12)
- [ ] Layouts: facecam-over-gameplay split · face-tracking crop for IRL streams · 2–4 streamer grid (Same Moment) · countdown compilation (Daily Report)
- [ ] Animated word-by-word captions in English, Hindi or Hinglish; translated captions for World Heist
- [ ] Heading, Case #, Wanted-Level stars, watermark, end card
- [ ] Auto-bleep (beep / mute / sound effect; light / medium / strict), with censored captions to match
- [ ] Music detection: mute copyrighted music (including in-game radio)
- [ ] Zoom-punch and shake at the peak moment, sound-effect library
- [ ] Even loudness on every clip, 1080×1920 export using the Mac's video encoder
- [ ] Cover-frame picker (best expression frame plus heading)

✅ **Done when:** it outputs a finished, post-ready clip in under 60 seconds.

### Phase 5 — Quality and safety gate (Days 13–14)
- [ ] **Check 1 — Content:** nudity → auto-drop · gore · slurs · minors · personal info (addresses, phone screens) · hook score
- [ ] **Check 2 — Quality:** reads frames to confirm heading, captions and watermark are visible; nothing in the area covered by app buttons; length, resolution, loudness; title and hashtag limits
- [ ] **Check 3 — Risk:** creator permission · music · official Rockstar footage · how much we added · past claims → **Low / Medium / High** (High never reaches you)
- [ ] One automatic fix attempt before dropping a clip; every drop is logged with its reason

✅ **Done when:** only clips that pass all 3 checks reach Telegram, with their scores shown.

### Phase 6 — Auto-posting (Days 15–17)
- [ ] YouTube Shorts via the Data API (uploads stay private until Google's audit passes, then go public automatically)
- [ ] Instagram Reels and Facebook Reels via the Meta Graph API
- [ ] Captions and hashtags tuned for each platform; streamer credit always included
- [ ] Posting schedule: 3–5 slots a day at India and US peak times; **staggered** (not the same second on every platform)
- [ ] Retries plus a Telegram alert if a post fails; `/delete 142` removes a clip everywhere
- [ ] Copyright and strike monitor: checks for claims and alerts you instantly

✅ **Done when:** `/approve` → the clip is live on all 3 platforms on schedule.

### Phase 7 — Signature formats (Days 18–21)
- [ ] 🌍 World Heist: automatic translated-clip pipeline
- [ ] 🎭 Same Moment, 4 Streamers: automatic grid builder
- [ ] 📰 Daily Heist Report: builds the top-5 countdown every night, ready by 21:00
- [ ] 🇮🇳 Desi Mode versions
- [ ] 📁 Case numbering and Clip Court prompts

✅ **Done when:** each format produces at least one approved post.

### Phase 8 — Learning loop and analytics (Days 22–25)
- [ ] Pulls views, watch time and shares for every post (YouTube Analytics, Instagram Insights)
- [ ] `/stats` plus a **weekly report** in Telegram: best streamer, best format, best posting time, best heading style
- [ ] Feeds the results back into the moment ranking (it learns what **your** audience likes)
- [ ] A/B tests headings (posts the same clip with different headings to different platforms)
- [ ] Campaign earnings tracker (views × rate)

✅ **Done when:** the weekly report arrives on its own and the rankings adjust.

### Phase 9 — Extras (later)
- [ ] Trend watcher: rising GTA VI topics (new updates, easter eggs, glitches) put relevant moments first
- [ ] Duplicate filter: skips moments that are already viral on other channels
- [ ] TikTok (needs app approval) and X
- [ ] Long-form weekly compilation for YouTube (8–10 minutes, more ad income)
- [ ] Your own GTA VI gameplay clips (100% safe content) using the same editor
- [ ] Mini dashboard webpage

---

## 4. Rules the system enforces
- Credit the streamer in every caption.
- No nudity (auto-drop), no harassment of strangers, no slurs, no misleading headings.
- Prefer streamers in paid campaigns or who have given permission; pause a streamer automatically after any claim.
- Every clip must add our layer (heading, captions, translation, brand).
- Never use Rockstar logos, fonts or official trailers.

## 5. Running costs
| Item | Cost |
|---|---|
| ffmpeg, Whisper, yt-dlp, Telegram, platform APIs | Free |
| Claude API (ranking, captions, checks, translation) | ~₹1–5 per clip |
| Mac running daily | Electricity only |

## 6. Realistic expectations
- Weeks 1–2: tuning; expect low views while the platforms "learn" the channel.
- Paid campaigns pay at $1–2 per 1K views, so 1M views a month is roughly $1–2K.
- Early on, consistency (3–5 good clips a day) matters more than volume.

---
_Sources: Streams Charts (GTA 6 day-1 recap), Variety, OpenClip campaign tracker, YouTube Shorts search "gta 6 clips" (26 Nov 2026)._
