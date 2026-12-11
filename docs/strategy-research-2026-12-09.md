# New content strategy: research notes (started 9 Dec 2026, updated 10 Dec)

# 📌 CURRENT STATE (10 Dec)

**Why:** Instagram limits the account for "duplicated content that doesn't belong to you" (streamer footage). New plan: streamer clips stay on YouTube/Facebook only, and every platform gets our own layouts built from non-streamer gameplay.

**✅ Decided and built**
- **11 layouts, all final** (code in `gtc/`, one folder each in [`layouts/`](../layouts/README.md) with the preview video and its notes):

  | # | Layout | Sound | Platforms |
  |---|---|---|---|
  | 1 | Desk / monitor (user's own room clips) | Music on upload | IG · YT · FB |
  | 2 | Full-screen aesthetic | Game quiet (35 %) + music | IG · YT · FB |
  | 3 | Guide card + voice captions | Our narrator | IG · YT · FB |
  | 4 | Fast find | Our narrator | IG · YT · FB |
  | 5 | Labelled showcase | Our narrator (game 30 %) | IG · YT · FB |
  | 6 | Voice-led story guide | Our narrator (game 30 %) | IG · YT · FB |
  | 7 | Music-only numbered list | **Silent**, music on upload | IG · YT · FB |
  | 8 | Glitch guide + pixel censor (**only when necessary**) | Our narrator (game 30 %) | **YT first** |
  | 9 | Streamer clip: **bubble or card only** | Streamer voice + game | **YT · FB only** |
  | 10 | Chaos square (NPC pushes/throws) | Game sound | IG · YT · FB |
  | 11 | Clean window (no text) | **Silent**, trending music on upload | IG · YT · FB |
- **Every render:** 1080p · 30–40 s · seamless loop · no end card · no Follow pop-up · SDR footage only · our badge, never the GTA VI logo.
- **Streamer clips** (Layout 9) render only as the bubble or the card. Live in the bot.

**✅ Decided, not wired into the bot yet**
- **Daily plan:** 2 streamer clips (YT + FB) + 3 new-layout videos (all platforms) → YouTube 5, Facebook 5 (03:30 · 07:30 · 13:00 · 17:30 · 23:30 IST), Instagram 3 (08:00 · 13:00 · 18:30 IST). The settings still have the old 4-slot plan.
- **Resources: ✅ final (user, 10 Dec).** Every YouTube link, by category and numbered, is in [`RESOURCES.md`](../RESOURCES.md) (the research behind them is in section 4 onwards here). Rule (user, 10 Dec): when the user names a channel or a type of video, list all its video links there. Nothing downloads from them automatically yet.

**📅 Content plan 11 Dec – 5 Jan:** [`CONTENT_PLAN.md`](../CONTENT_PLAN.md): 130 videos (78 new-layout + 52 streamer) = 338 posts, day by day with a source # for each. ⚠️ Found 10 Dec: the YouTube login expired, nothing has posted since 5 Dec (18 clips overdue); the user has to sign in again (`python -m gtc youtube-login`).

**⏸ Paused / off**
- **Facebook and Instagram posting** is paused (they're posted by hand from the meta-pack).
- **The streamer finder is off** since 10 Dec (`finder.enabled: false` in `config/settings.yaml`): no stream scans, mission scans or moment finding, so no new streamer clips are made. The bot keeps reviewing and posting the clips already scheduled (29 on 10 Dec) to YouTube. Turn it back on (and restart the bot) when the 2-a-day streamer plan should start.
- **Cleanup (10 Dec):** 14 GB of finished clips, old downloads, backups and old previews moved to the Trash folder "GTC cleanup 2026-12-10".

**⏳ Still to build (when the user says go)**
1. **Footage pipeline:** download from the resource channels (SDR, ≤1080p), find good no-facecam moments (the picture-based scene finder at the end of this doc).
2. **Layout picker:** which layout each clip gets (see "Which idea goes in which layout" below).
3. **Writing:** Claude writes the narrator scripts, list items, labels and hook lines.
4. **Schedule:** 5 YouTube/Facebook slots with 13:00, Instagram at 08:00 / 13:00 / 18:30, the 2 + 3 daily split, `ig_picks` never takes streamer clips.
5. **Layout 8 censor boxes** stay a manual step, checked with `check_sheet()` before every post.

---

## 1. Why we're changing strategy

- **27 Nov:** Instagram limited the account ("can't be recommended to people who don't follow you") for sharing content that may not be ours.
- **9 Dec:** we asked for a review. Instagram's answer: "duplicated and it doesn't belong to you". The limit stays.
- **Cause:** the reels are streamer footage. Our narrator and freeze-frame card (`gtc/commentary.py`) didn't change that, because most of each reel is still the streamer's stream.
- **At the time of writing,** the meta-pack still gave Instagram 4 narrated streamer reels a day, plus photo posts from stream frames and posts from Rockstar screenshots. Only the carousels (`gtc/carousel.py`) and insight cards are 100% ours.

**What usually lifts the limit:**
1. Delete the flagged posts (Settings → Account Status → "Content that may not be yours"). Delete them rather than archive them.
2. Post nothing from other people's footage on Instagram for about 30 days.
3. Request a review only after that.

**Rules to keep in mind:**
- **Music and cuts alone don't make a reel ours.** Meta counts them as "minor edits".
- **Add music in the Instagram app** from its library. A popular song inside the video file usually gets the reel muted or blocked.
- **Free-to-use footage helps with "doesn't belong to you",** but many pages post the same clips, so Instagram can still mark them as duplicates. Our own text or story on each reel helps most.
- **Recording our own gameplay** (PS5/PC capture), or a streamer's written permission, is the only full fix.
- **Nudity:** see the "Topless glitch / swimwear" section for the agreed line (bikini and back view OK, front only with a censor bar on every frame).
- **Copyright:** Rockstar rarely claims gameplay or cutscene videos. Claims come from record labels' Content ID when a licensed song plays in a cutscene or on the car radio, so avoid scenes with real songs.
- **Cutscenes and Instagram:** every player gets the identical cutscene, so thousands of pages post the same shots, which makes them the easiest for Instagram's duplicate check to match. Always add our own voice or text.

## 2. Our 39 saved reels (@thegrandtheftclipper → Saved)

There are 37 reels and 2 picture posts, almost all from 20 Nov – 8 Dec.

| Likes | Account | What it is |
|---|---|---|
| 1M | shady00018_ | Throwing basketballs at people on the beach, "Part 4" of a series |
| 543K | meeny_nya | "I FOUND HEAVEN": cats, a clip from their own Twitch stream |
| 376K | river_thefur | "Trust me, you will want it!" (item unclear) |
| 260K | tusharxog | Vice City "city of stars", from their own stream |
| 259K | gta.5.empire | The secret Fast & Furious car you can keep |
| 209K | shawkeenlive | Spider-Man Corvette |
| 207K | fabh_ | The vault mission compared with Fast Five, with a personal caption about Paul Walker |
| 201K | helloogaming | $1.2M diamond Patek Philippe |
| 182K | karski_gaming | Jason & Lucia's matching tattoos |
| 104K | boykingofficial | Free widebody Skyline GT-R & garage |
| 96K | trendsettinqs | Best tattoo shops |
| 83K | hn_gamingz | PS5 colour settings |
| 70K | bulba1x | Best cars |
| 70K | eubrunoandrad | Pink Porsche (Lucia) |
| 45K | stormtroopin5 | "Game of the year", with a song |
| 39K | clippin_art | Dead whale bursts, meteorite inside (credits Postmode's footage) |
| 30K | aliyahorozco | Inside Hair by Clair (salon) |
| 20K | ash.blastt | Clothing stores, "rate the fit" |
| 13K | chloeyummyx | "I can't believe I found it" |
| 7K / 789 | oliverkill_ | Lucia outfit picture posts |
| 5.2K | hookitupangler | How to catch a tuna |
| 3.8K | devv.plays | "GTA 6 is peak", cinematic |
| 3.3K | oledgamer | GTA 6 vs RDR2 |
| 3.2K | ry.buckets | Cap-breaking gun recoil |
| 3.2K | cyttorakplay | Jason "certified lover boy" |
| 2.6K | npcunion | "One too many beers in the sun" |
| 1.5K | deathh_eaterr | Lucia outfit finds |
| 1.2K | byrd1988ofc | #gta6 |
| ≤1K | others | $70K secret location, Lucia & Jason love, mermaid outfit, red Senna, "mission girly", "don't joke with Jason girl", GTA 5 canvas shoes, Lucia outfit glitch, a Japanese cinematic, a Lauren Hamden joke |

**What they have in common:**
1. **The top ones are the creators' own gameplay** (people playing, streamers posting their own clips). Only clippin_art (39K) is a clip page like ours.
2. **Finds and guides** (secret cars, locations, outfits, money spots, "how to get X") get saved and shared.
3. **Big text on screen in the first second** ("$3,000,000 McLAREN SENNA", "BEST TATTOO SPOTS IN GTA 6").
4. **Series do well** (the 1M reel is part 4).
5. **Lucia and fashion is a big theme.**
6. **Captions give the exact location and end with a question.**

## 3. Saved reels matched to YouTube source videos

| Topic | Saved reels (likes) | Source videos | Fit |
|---|---|---|---|
| Secret / free cars | F&F car 259K · Spider-Man Corvette 209K · Skyline 104K · Best cars 70K · Pink Porsche 70K | [Caspahz 25 free cars](https://youtu.be/7C4w2eLLjiM) 521K · [LunarGaming Randy's list](https://youtu.be/FeZgt7pZ7NI) 573K · [Arekkz free supercar](https://youtu.be/U-_xJamRv64) 236K · [DPJ F&F cars](https://youtu.be/m8touRIwKkQ) · [Paul Walker car](https://youtu.be/UOOoHDzfhWk) 118K · [Spider-Man Coquette](https://youtu.be/sm3x2KG82OQ) · [Pink Porsche GosuNoob](https://youtu.be/RnkQ7aahTX8) 225K · [Pink Porsche Incredilags](https://youtu.be/Q0P9LepOBBA) 195K | ✅ One reel per car |
| Secrets / easter eggs | Whale 39K · "found it" 13K · $70K spot | [T5G 30 secrets](https://youtu.be/V9JgeA64VYE) 2.2M · [Any Austin](https://youtu.be/Yb9r-EMxrbw) 5.3M · [gameranx top 20](https://youtu.be/Qcs8zj9NPlA) 909K · [Hazard 10 locations](https://youtu.be/idWkj21Uos0) · [Postmode whale](https://youtu.be/7lCCZB39adY) | ✅ |
| Watches | Patek 201K | [Incredilags all 34 watches](https://youtu.be/lhcCelwf1p4) 141K · [Sammy Yammy Patek](https://youtu.be/qA2af4sSXRc) | ✅ 34 reels |
| Fashion / salon | Salon 30K · stores 20K · outfits | [Arekkz 16 stores & salons](https://youtu.be/pBXkXR-XQ8w) 858K · [Mute Lucia outfits](https://youtu.be/SO_JLt1pJNg) 238K · [Mr Lawrence every item](https://youtu.be/UuxCvTn_tpc) 413K · [TJRH every store](https://youtu.be/zKjyPqk8v4w) 350K · [MexicanMacho Lucia outfits](https://youtu.be/G_20UiAgazk) · [Vice Vixen hair & nails](https://youtu.be/07WckOzCYEQ) · [AngelMelly Lucia baddie](https://youtu.be/B4KmwdYF6Ss) | ✅ |
| Tattoos | Matching 182K · shops 96K | [Grand Theft Guides 11 shops](https://youtu.be/6VmsusD1_CY) 347K · [Joe Iz all tattoos](https://youtu.be/M07tnke_N6w) · [Bit Hectic prices](https://youtu.be/EisqGyqq-Vc) · [Ernest Gamingway matching tattoo](https://youtu.be/cc6C7KZTAo4) · [vAnother Level tattoo mission](https://youtu.be/brY6_S_qc7I) | ✅ |
| Couple moments | Lover boy 3.2K etc. | [Dan Allen breakup scene](https://youtu.be/s74R7LD41eA) 1.4M · [xGarbett names in a tree](https://youtu.be/sS9UqwupxdI) · [Dan Allen orca](https://youtu.be/Hdp5cMTzN80) 1.2M | ✅ |
| NPC trolling / funny | Basketball 1M · beers 2.6K · recoil 3.2K | See section 6 | ⚠️ The top ones are the creators' own series |
| Guides / settings | PS5 colours 83K · tuna 5.2K | [GamingTech HDR](https://youtu.be/_GO-qYgeajA) 304K · [Save Worth HDR](https://youtu.be/iL9YrJ5HrkM) · [Dylan deep-sea fishing](https://youtu.be/Hrbt-cvHMkc) 3M · [Form GTA monster fish](https://youtu.be/r5Im4x75HVA) | ✅ |
| Beach / cinematic / vibes | City of stars 260K · Fast Five 207K · song 45K | See section 5 | ⚠️ These reels sell the creator's story or music |
| Pets | Cats 543K | Only tiny clips | ❌ |

## 4. The user's first example links (full walkthroughs)

- [MKIceAndFire – full game walkthrough, no commentary](https://youtu.be/0XRBBLuuFB4) (34 h, 2.6M)
- [Gamer's Little Playground – full game walkthrough, no commentary](https://youtu.be/9DFDdPQjraU) (YouTube has age-restricted it)
- [Super PG – free roam, exploring Ocean Beach](https://youtu.be/02jxRPGhZgw) (18 min, 47K)

Note: the bot's current search (`sources.search` in `config/settings.yaml`, `gtc/sources.py` `_scan_search`) skips "no commentary" videos on purpose.

### ⭐ All full gameplay found with no streamer (no facecam, no commentary)

**➕ Added by the user (9 Dec, evening):**
- [Bryan Stephanois – "GTA 6 C'est parti" (live stream VOD)](https://www.youtube.com/live/mhkAmHgzEgo): 2 h 17 min, 1080p SDR, streamed 9 Dec (French channel, only a few views so far). The thumbnail shows a clean beach cutscene (Lucia in a bikini with Jason), no facecam. **Check before clipping:** whether a streamer voice or facecam appears anywhere (stream rule: crop a fixed facecam out, never blur; replace the voice with our own sound). Good for beach/vibes clips (Layouts 2, 6, 11) and story moments.
- [Osprey Gaming – "Jason And Lucia Are Millionaires | New Five Star House In Ocean Beach" (PS5)](https://youtu.be/NWj5kr919nU): 20 min, 43K views, 6 Dec. The 2160p version is **HDR10, so download the SDR version** (SDR goes up to 1440p, which is plenty for 1080p output). Luxury house / Ocean Beach tour: good for Layouts 5 (showcase), 6 (story), 11 (clean) and 1 (desk). Check for commentary before using the sound.


**Story walkthroughs**
- [MKIceAndFire – Walkthrough Part 1, 4K PS5 Pro](https://youtu.be/YDNs_sPEcJc) (4 h 21 min, 14.0M)
- [MKIceAndFire – Full game, 4K PS5 Pro](https://youtu.be/0XRBBLuuFB4) (34 h, 2.6M)
- [Gamer's Little Playground – Full game 4K](https://youtu.be/9DFDdPQjraU) (YouTube has age-restricted it)
- [AFGuidesHD – Walkthrough Part 1](https://youtu.be/ARwju5Gyk64) (47 min, 1.1M)
- [Champs Network – Full game Part 1, 4K HDR](https://youtu.be/T65v0O35alA) (1 h 7 min, 90K)
- [GamerANH – Perfect walkthrough, Chapter 1](https://youtu.be/al3H47Q-A5M) (30 min, 27K)
- [Aquish GTA – Mission #2 "Gone Fishing"](https://youtu.be/RnT77s4M9PQ) (22 min, 22K)
- [PressStartPlay – "No Copyright" walkthrough Part 1](https://youtu.be/cmbyetOax5k) (44 min, 4K)

**⭐ Ghelos: full game in 5 parts, 4K60, no commentary (added by the user, 9 Dec)**
Brazilian channel. Captured on console at 30 FPS and processed to 60 FPS. "Legendado" means **Portuguese subtitles are on screen** during dialogue, so pick parts without subtitles (driving, free roam, action) or crop them out.
- [Parte 01](https://youtu.be/5LtYXkaU2mg) 5 h 44 min · [Parte 02](https://youtu.be/XbYlhumIVmE) 4 h 45 min (⭐ user picked) · [Parte 03](https://youtu.be/ugFa2juCdqA) 5 h 5 min · [Parte 04](https://youtu.be/E1b1EKSDA0Y) 7 h 31 min · [Parte Final](https://youtu.be/6CLxcxmSS-4) 10 h 37 min (Vice City luxury part)
- Same creator, other videos:
  - [Secret mission: the Bigfoot hunt](https://youtu.be/T7zgsTJVPWY) 270K
  - [Serial killer mission + all endings](https://youtu.be/OP8vPKGHhos) 27K
  - [Red Hulk mission + all endings](https://youtu.be/6ex1zxiB7NY) 34K
  - [Lucia and the pink Porsche](https://youtu.be/RhyGrFX-8pE) 173K (says "DLSS 5", so check it)
- Their "Filme do Jogo" (game movie) videos are cutscene cuts; same cautions as other cutscenes.
- About **34 hours** of clean footage in total, a good bulk source.

**⭐ Saved channel (user, 9 Dec): MrJhonny — no streamer face AND no streamer voice**
- Channel: [@MrJhonny723](https://www.youtube.com/@MrJhonny723) · streams: https://www.youtube.com/@MrJhonny723/streams
- Example: [GTA 6 LIVE 🔴 Bank robbery, stealing supercars & crazy police chases](https://www.youtube.com/live/DNOjvdZpZpw) (live on 9 Dec)
- Pure gameplay with game sound only, so it fits every new layout (our narrator / music on top), and the voice doesn't need removing.

**⭐ More no-face stream VODs (found 9 Dec; face checked on frames, all SDR)**

| Video | Channel | What | Length | Views |
|---|---|---|---|---|
| [AcDDVF3-_N8](https://youtu.be/AcDDVF3-_N8) | MrJhonny | Welcome to Vice City | 11:55 | 35K |
| [I1CLDyJL7TU](https://youtu.be/I1CLDyJL7TU) | MrJhonny | Chapter 5, best ending | 11:55 | 19K |
| [ysbqpxsaDb0](https://youtu.be/ysbqpxsaDb0) | GTA Series Videos | 100% walkthrough Pt 1, 4K, no commentary | 10:37 | 1.33M |
| [NygbUcwILO8](https://youtu.be/NygbUcwILO8) | GTA Series Videos | Pt 2 | 11:55 | 566K |
| [ovKwLhdHFA4](https://youtu.be/ovKwLhdHFA4) | GTA Series Videos | Pt 16 | 11:26 | 42K |
| [CjuXgo28_nE](https://youtu.be/CjuXgo28_nE) | Sirloin | Full game 100% 4K, no commentary | 10:58 | 1.7M |
| [Yvt6gRUPbjc](https://youtu.be/Yvt6gRUPbjc) | Sirloin | same series | 11:22 | 900K |
| [snAEwxMgHUc](https://youtu.be/snAEwxMgHUc) | Sirloin | Full ending | 9:26 | 879K |
| [BGUTv2K_SWs](https://youtu.be/BGUTv2K_SWs) | Shirrako | Walkthrough Pt 1, 4K PS5 Pro | 11:54 | 3.79M |
| [FE0rJicoBXU](https://youtu.be/FE0rJicoBXU) | Shirrako | Pt 2 | 11:46 | 825K |
| [RfKOBr9FOE4](https://youtu.be/RfKOBr9FOE4) | Shirrako | Pt 4 | 10:38 | 461K |
| [akMuwfhCOQg](https://youtu.be/akMuwfhCOQg) | MELOO | Full story playthrough | 11:38 | 1.70M |
| [JHYn2rMl7Ko](https://youtu.be/JHYn2rMl7Ko) | MELOO | Final part & ending | 11:55 | 454K |
| [2EaoIgWAW5g](https://youtu.be/2EaoIgWAW5g) | LuxeDude | 10 hours free roam | 10:25 | 542K |
| [pJ9YLoSeB9g](https://youtu.be/pJ9YLoSeB9g) | LuxeDude | 6 hours free roam, Lucia + Jason | 6:03 | 6K |
| [IffDeif_RBI](https://youtu.be/IffDeif_RBI) | Putther | Exploring the map | 10:07 | 422K |
| [sVfoRNY4tBc](https://youtu.be/sVfoRNY4tBc) | XpertThief | Free roam, exploring | 4:15 | 220K |
| [GBArGIrrfKo](https://youtu.be/GBArGIrrfKo) | XpertThief | Free roam challenges | 5:22 | 114K |
| [QIwAVaxeMOo](https://youtu.be/QIwAVaxeMOo) | XpertThief | Supercars, Scarface mansion | 3:48 | 78K |
| [LgqkO9j290E](https://youtu.be/LgqkO9j290E) | jmwFILMS | Map & 5-star wanted | 3:54 | 167K |
| [OKGDFLR77F8](https://youtu.be/OKGDFLR77F8) | Mercado Gaming | Free roam [No FaceCam] | 8:41 | 8K |

- **Channels that stream with no face regularly:** [MrJhonny](https://www.youtube.com/@MrJhonny723/streams) (~20 VODs of ~12 h) · [GTA Series Videos](https://www.youtube.com/@GTASeriesVideos/streams) (Parts 1–19 + finale, 4K) · [Sirloin](https://www.youtube.com/@Sirloin1/streams) (4K) · [Shirrako](https://www.youtube.com/@Shirrako/streams) (4K) · [XpertThief](https://www.youtube.com/@XpertThief/streams) · [LuxeDude](https://www.youtube.com/@LuxeDude-/streams) · [Putther](https://www.youtube.com/@putther/streams)
- **No face ≠ silent:** Putther, jmwFILMS, XpertThief and LuxeDude likely talk over the gameplay; GTA Series Videos shows a Twitch-drops banner at the top.
- **Age-restricted:** many VODs (MrJhonny, some Sirloin/Shirrako/MELOO) need an age-verified YouTube login in Safari before yt-dlp can download them.
- **Throttling:** YouTube refused (403) after ~20 parallel reads, so pace the downloads.
- **HDR (avoid or get the SDR version):** DayDream Gaming JOWgAFCzon0, Pineapple Express P1JHukLmHFQ, NoAnnoyingCommentary 1ttGc9enBF4.

**Free roam (no missions)**
- NoAnnoyingCommentary (all ~50 min, 4K PS5 Pro, no commentary):
  - [Poor & rich areas](https://youtu.be/Zg2gz3VJHf4) 404K · [Robberies & shootouts](https://youtu.be/CzP-iVaYdi0) 256K · [Poor & rich areas 2](https://youtu.be/tCXOIZUlICE) 186K
  - [Police cars & NPC interactions](https://youtu.be/tvKUBDtWpYo) 158K · [The swamp](https://youtu.be/ge2lwesJUEI) 149K · [Exploration & robberies](https://youtu.be/uV0NuIjvbVE) 127K
  - [Robberies & shootouts 2](https://youtu.be/DB807Rc1EvM) 92K · [Pure open world](https://youtu.be/_d2-nC9KybA) 47K · [Rich areas](https://youtu.be/WYN2XNYzYGc) 33K
  - [Swamp & offroad](https://youtu.be/bI_iL-jWTK8) 23K · [Vice Beach](https://youtu.be/yzW59MKEJTc) 11K · [Chaos at Vice Beach](https://youtu.be/ECQTnA_fV2Y) 8K
- DubStepZz (4K):
  - [Massive open world](https://youtu.be/072Z5TcIVUY) 1.3M · [Ray tracing](https://youtu.be/8zpkGW2DGCo) 1.0M · [Free roam PS5 Pro](https://youtu.be/QZa7WhJhPWU) 689K
  - [Shopping mall](https://youtu.be/ekMSlCuS-sY) 633K · [Exploration is insane](https://youtu.be/z36_OFTtKtE) 502K · [First time in Vice City](https://youtu.be/foYHrm5PYME) 379K
  - [Vice Beach](https://youtu.be/E_FnMzmbhy4) 98K · [Map exploration](https://youtu.be/51g9WYDlUsA) 52K
- Ajin: [Beaches & Vice City](https://youtu.be/DQqv-E4guu8) 650K · [Hijacking & police](https://youtu.be/jyfHzP7PjmQ) 187K
- [Josh Laddz – 1 hour free roam, no commentary](https://youtu.be/nZz58NecuKs) 25K
- GRIZZLY BEAR: [Jason free roam](https://youtu.be/pcsN0i4sdIE) 52K · [Deep forest](https://youtu.be/5bBIdCbIgsY) 54K
- [MELOO – Driving the full map](https://youtu.be/6bLZ0CnG-XA) (50 min, 302K)

**Long relaxing walks and drives (hours of clean footage)**
- DayDream Gaming:
  - [Driving around Leonida](https://youtu.be/JOWgAFCzon0) 3 h 55 min, 472K
  - [Beach walk](https://youtu.be/2Uzcdd53Yow) 1 h, 198K
  - [Walking across Vice City](https://youtu.be/mvLadQ88OMo) 3 h 20 min, 40K
  - [Rainy night walk](https://youtu.be/HQvJ-AIxOz4) 6 h, 38K
- Dreamscape Gaming: [Night walk](https://youtu.be/CUamH_acGmQ) 1 h 8 min, 78K · [Cruising Vice City & Leonida](https://youtu.be/iSH2TycNv-U) 1 h, 82K
- Atmospheric Game Walks: [Neon night walk, first person](https://youtu.be/I9IMPw3s6_M) 3 h 27 min, 31K · [Neon city walk](https://youtu.be/x0BPg2eLeGE) 2 h, 30K
- [Munoa – Forest walk](https://youtu.be/1C2o0m3VYPU) (32 min, 463K)

**Free to use (the channel gives permission):** see section 5 (Fox, GameOn Sonu, Playlon, GTA 6 No Copyright Gameplay, WAiNK).

**Cutscene "movies"** (usable with care). Rockstar rarely claims gameplay or cutscene videos; these have stayed up with hundreds of thousands of views. The real risks:
- **Licensed songs** in cutscenes and on the car radio, where record labels' Content ID claims or mutes the video.
- **Instagram duplicates:** every cutscene is identical for every player, so the same shot is posted by thousands of pages, which is the easiest kind for the duplicate check to match.
- **Story spoilers,** which some viewers hate.

Pick scenes without licensed music, and add our own voice or text.
- [Gamer's Little Playground](https://youtu.be/0LGKON4mJpU) · [Shirrako](https://youtu.be/Rh6pNkapKjo)

## 5. ⭐ Idea 1: Beach / cinematic / vibes edits (add music + edit)

### ⭐ Munoa: peaceful 4K walks (added by the user, 9 Dec)
- [Peaceful Walk & Kayaking at Emerald Springs](https://youtu.be/AejPMOUJejs): 36 min, 4K, **359K**, 27 Nov. Turquoise spring water, brick paths, nature, wildlife, ambient sound only, no commentary.
- [Relaxing Walk in the Forest, realistic NPCs](https://youtu.be/1C2o0m3VYPU): 32 min, 463K
- [Relaxing Dive in the Ocean, realistic sea life](https://youtu.be/L-9RwN4SYLc): 31 min, 91K
- [Relaxing Forest Walk, day to sunset](https://youtu.be/DfjnAwNqZac): 38 min, 45K
- [Peaceful Walk Along a Secluded Beach](https://youtu.be/Ah3VNAMkZIM): 1 h 13 min, 8K

Clean, slow, 4K, with no HUD clutter. A perfect fit for Layout 2 (full-screen aesthetic) and Layout 1 (desk/monitor). Titles say "DLSS 5", so check a few frames to make sure it's the real game and not a mod.

### Free-to-use footage (check each description for the terms)
- [Fox – Free To Use Gameplay #1](https://youtu.be/rlluMwJXbqg) · [#4](https://youtu.be/tEEu1JvmSj4) · [#6](https://youtu.be/JP1hFy04VGk) (~1 h each)
- [GameOn Sonu – No Copyright 4K 60FPS](https://youtu.be/yQkb6x6IavY) (10 min)
- [GTA 6 No Copyright Gameplay – 4K open world](https://youtu.be/qJBh49SytJw) (9 min)
- [Playlon – Free to use 60FPS](https://youtu.be/KGPht-3mp9Y) (10 min)
- [WAiNK – Cinematic drone shots, no HUD, no music](https://youtu.be/WHLjGuhgMds) (2 min)

### Cinematic / no HUD
- [LugovoisesGames – No HUD feels like a movie](https://youtu.be/_uZS3MGhsDE) (11 min)
- [wpociej – 22 min cinematic driving, sunset to night](https://youtu.be/_C66WzUeN9c)
- [wpociej – 11 min cinematic boat ride](https://youtu.be/wOC1MH-DRZs)
- [Relaxed GTA6 – Part 1](https://youtu.be/WvPrwB41EtE) · [Part 2](https://youtu.be/CkwfgxRcuBc) (no HUD, no crosshair)
- [No HUD Gaming – Driving through Vice City](https://youtu.be/i64Pp3-yYsw)

### Beach and sunset
- [Dattrax – Most realistic beach](https://youtu.be/i_ctNQMWlso) (41 min, 894K)
- [DayDream – Relaxing beach walk 4K HDR](https://youtu.be/2Uzcdd53Yow) (1 h, 198K)
- [Lootward – Ocean Beach day & night](https://youtu.be/uf6dkj75cng) (57K)
- [Abyss Breakdown – Rain approaching Vice City Beach](https://youtu.be/Gu4DMCA8F0w) (126K)
- [GameV – Ocean View beach rampage & exploration](https://youtu.be/1pqen5CCWnI) (882K)
- [Ajin – Free roam, beaches & Vice City](https://youtu.be/DQqv-E4guu8) (650K)
- [DubStepZz – Free roam Vice Beach 4K](https://youtu.be/E_FnMzmbhy4) (45 min)
- [NoAnnoyingCommentary – Exploring Vice Beach](https://youtu.be/yzW59MKEJTc) (55 min)
- [NAITRIKS – Porsche sunset drive](https://youtu.be/CTJ90QKitcQ) · [Cayman sunset, Vice Beach waterfront](https://youtu.be/gfOgoMTrVFI)
- [Rackz – Supercar Miami sunset drive](https://youtu.be/xDTjZHaARQc)
- [Hobby Cantina – Sunset cruise to Vice City](https://youtu.be/pB3Q9GJqvZg)

### Night, rain and neon
- [Kujees – Relaxing night drive](https://youtu.be/jJhM7lXWabk) (1.1M)
- [GameV – Vice City at night looks too real](https://youtu.be/0ron1ooseGo) (495K)
- [DayDream – Driving around Leonida 4K HDR](https://youtu.be/JOWgAFCzon0) (3 h 55 min, 472K)
- [NOVEMBER 19 – Beautiful night drive](https://youtu.be/mlEZwOTCRss) (190K)
- [BO4KO – Night walk & BMW drive](https://youtu.be/tA5FRvsyT7E) (137K)
- [Dreamscape – Night walk, no commentary](https://youtu.be/CUamH_acGmQ) (78K)
- [BlkOrca – Night drive RS5](https://youtu.be/q5oFb5BgVec) · [heavy rain & storm](https://youtu.be/AjeV7hSgEGs)
- [DayDream – Rainy night walk](https://youtu.be/HQvJ-AIxOz4) (6 h)
- [TmarTn2 – Hurricane gameplay](https://youtu.be/g2Z39gr_b1I) (534K)

### Boats, helicopters and trains
- [Tricky Guy – Most beautiful train journey](https://youtu.be/xNzJxSu0VWY) (455K)
- [DavidGTA – Flying over Vice City](https://youtu.be/NjpkR2BrFj0) (95K)
- [BossUK – Whole Vice City by helicopter](https://youtu.be/VgjJambtzuY) (65K)
- [GROOT – Whole map by helicopter & plane](https://youtu.be/tauVIlAA_I8) (62K)
- [ECH Gaming – Port Gellhorn harbor boat tour](https://youtu.be/0Siv0P-4V0Q) (48K)

**An example of the format working:** [Dan Allen – Lucia's emotional drive (with a song)](https://youtu.be/v1dkh137kQ8): 3 min, 381K.

### Streamer streams with beach/ocean time (scenes sit inside long streams)
| Stream | Views | Notes |
|---|---|---|
| [TheBurntPeanut – First look at Vice City](https://youtu.be/pTtymg2_mpw) | 457K | VTuber, **no facecam** |
| [TheBurntPeanut – Saves GTA's wildlife](https://youtu.be/LSxcRSsbOzk) | 67K | No facecam |
| [Typical Gamer – 1 hour free roam](https://youtu.be/cyAPzaLcEsM) | 3.0M | |
| [Typical Gamer – Cruise ship](https://youtu.be/s383rL0WgV0) | 1.2M | Ocean |
| [Typical Gamer – Giant crab easter egg](https://youtu.be/xPC-827tTa0) | 309K | Beach |
| [Techno Gamerz #4 – Treasure hunting in the ocean](https://youtu.be/Dz0naoD1QWo) | 15.6M | Ocean |
| [Techno Gamerz #1 – First day in Vice City](https://youtu.be/169ZzvPxvvM) | 42M | |
| [IShowSpeed – Exploring Vice City](https://youtu.be/izXcd-bU72k) | 11M | |
| [Mythpat – Supercars & full map](https://youtu.be/jSZK6H7AgBI) | 3.9M | |
| [Dattrax – Tiger to Vice City Beach](https://youtu.be/3zM8MbOZXH4) | 651K | |
| [CarryMinati – Back in Vice City](https://youtu.be/l-oEKLu4Y3w) | 4.3M | Beach bus chase |

**Problems with streams for vibes edits:**
- The streamer's voice has to be muted and the facecam cropped out (`clean_crop` already does the crop).
- The bot's moment finder picks loud hype moments; none of its 96 clips is scenic. Finding calm beach scenes would need a new scan that looks at the picture.

## 6. ⭐ Idea 2: Messing with NPCs (example: [npcunion – Vice Beach](https://youtu.be/FHcWGtF91DA))

The example: 14 min, 879K views, no commentary, no facecam, 4K. Jason steals drinks, pushes people and throws one into the ocean, and the NPCs fight back, film him and run. npcunion also posts on Instagram (our saved "beers in the sun" reel), so they are the most likely to report reposts.

### npcunion's series
- [Messing with NPCs on Vice Beach](https://youtu.be/FHcWGtF91DA) (879K)
- [Chaos on the beach again – Karens, influencers](https://youtu.be/psF_ak3Fk4E) (171K)
- [Jason visits the hood](https://youtu.be/D9vPukZO_9o) (126K)
- [Messing with animals at the zoo](https://youtu.be/lv9qj17C3xY) (93K)
- [Lucia kidnaps NPCs into her truck](https://youtu.be/NkiFDagfgA0) (62K)
- [Pool party trolling](https://youtu.be/0NCHELZPcHc) (18K)
- [Lucia back in the Keys](https://youtu.be/gVSnx3E9J_o) (15K)
- [Hotel pool flirting](https://youtu.be/hCaYpxCqass) (12K)
- [Jason menace on Vice Beach](https://youtu.be/NBVPchRnVA0) (8.5K)
- [Jason & Lucia take over Vice Beach](https://youtu.be/ghWgOvSPHig) (7.2K)

### Other channels
- [Zynxize – WTF & funny moments #3](https://youtu.be/GMZzFJsf844) (4.6M)
- [FoltynGaming – Followed an NPC for 24 h](https://youtu.be/sFSFMBy7zkw) (1.4M)
- [Sonny Evans – Let NPCs decide where I go](https://youtu.be/8DUCVZo1BKA) (841K)
- [HiPE – Most advanced NPC AI](https://youtu.be/ftyg8tV8vVY) (805K)
- [Chadoy – Robbing the richest NPCs](https://youtu.be/31sRC_lonNc) (644K)
- [ZERO FAME – Ocean Beach & NPC behaviour](https://youtu.be/K66nxKJ6tKc) (550K) — beach
- [Glooby – NPC AI is impossible](https://youtu.be/Aat4x2c1UC8) (367K)
- [ZelexFPS – 20 funny NPC encounters](https://youtu.be/zHCPenbcrAM) (321K)
- [GeorgePlays – Ragebaiting NPCs](https://youtu.be/0yEqpJ27WIA) (171K)
- [NoAnnoyingCommentary – Police cars & NPC interactions](https://youtu.be/tvKUBDtWpYo) (158K) — no commentary
- [MarleyThirteen – Rage baiting NPCs](https://youtu.be/RLcLasP2Kt4) (137K) · [Most annoying person](https://youtu.be/xsvchrXBdII) (114K)
- [MythicX – NPCs in front of a crocodile](https://youtu.be/8kZ0Z7ilMQ0) (125K)
- [Ernest Gamingway – Awkward NPC robs Lucia](https://youtu.be/72-piTRk68E) (114K)
- [Fudgy – Throwing NPCs off a train](https://youtu.be/dgH2EVJRLVQ) (97K)
- [VonsPOV – Wrecked the beach](https://youtu.be/k7tJum2JpTg) (61K) — beach
- [Remember Big CJ – NPC reactions & fights](https://youtu.be/HNhIQVx5JBI) (53K)
- [Lucia Vibes – Fighter jet on the beach](https://youtu.be/wtqZOTPTNfk) (17K) · [Burned down Vice Beach](https://youtu.be/TdxfF2n28Gg) (8K) — beach
- [Poppy Play – Yacht robbery on Vice Beach](https://youtu.be/bLxNeeD1ci4) (17K) — beach
- Basketball at NPCs (the 1M saved reel's idea): [Ryder Bp](https://youtu.be/mR0ADE9ZSUc) (30K)
- Streamers: [IShowSpeed films an NPC road-rage fight](https://youtu.be/eep-t45Hyp4) (150K)

### Sub-type: carry & throw NPCs (example: [byrd1988ofc reel](https://www.instagram.com/reel/DgfGhRGB70i/), in our saved reels)
- **What it is:** 34 s. Jason picks up a sunbathing NPC in a bikini, carries her over his shoulder along the beach for the whole reel, then throws her into the water. Caption: just "#gta6". The GTA VI logo sits on top of the video.
- **Numbers:** 1,196 likes, 9 comments, **1,760 shares**. More shares than likes is rare, and shares are what Instagram pushes hardest.
- **Watch out:** the camera stays on her backside most of the time. That's "suggestive" framing, so expect less reach to non-followers. Frame from the side or front-wide instead.
- **YouTube supply is small,** so it's an open niche:
  - [Botanko – Throw an NPC off a building](https://youtu.be/LymizCoBjBA) 283K
  - [Fudgy – Throwing NPCs off a moving train](https://youtu.be/dgH2EVJRLVQ) 97K
  - [Snide – Kidnap an NPC & bring them into your house](https://youtu.be/olIv8INiOQg) 13K
  - [Unspoken OUCH – Threw a seagull at NPCs](https://youtu.be/OenR9_2fj2s) 10K
  - [Leonida Daily – Pushing people off the pier, beach chaos](https://youtu.be/kO_LII1zv4A) 6K
  - [Ak_Gamer_08 – Threw NPCs into the water](https://youtu.be/XiHxWnCJnaM) 5K
  - [LostHopeFate – Suplexing old man into the ocean](https://youtu.be/mMD54JduiYE) 3K
  - [GamerXPAT – Pushing NPCs into water, all animations](https://youtu.be/3Gf5PimkSak)
  - [DJ Kuppa – Threw him into the ocean](https://youtu.be/hx4z1TBZWDo)
  - [Soul String – Carrying someone past the lifeguard towers](https://youtu.be/QXrUkEWJ5fI)
- npcunion's [Vice Beach video](https://youtu.be/FHcWGtF91DA) also throws an NPC into the ocean, and Kai Cenat's marathon has one ([clip](https://youtu.be/Hm7sMQijRcs)).

**Why it works:** one place and one character doing one thing per video. The NPC reactions carry it, so it needs no commentary. Every 14-minute video holds many 10–20 second reel moments.

## 7. ⭐ Idea 3: Beach rampage / chaos (example: [Hangarr57 – Killing NPCs on the beach](https://youtu.be/l-UFji0mwKk))

The example: 39 s, landscape 1080p, 1.06M views, 7.2K likes, uploaded on release day (18 Nov). It's the channel's only video, a raw clip with no edit, text or tags. It went viral because of the timing.

### Beach rampage
- [Champs Network – 5-star chase & rampage at Ocean Beach](https://youtu.be/8-DRGbQ1IXc) (7.7M)
- [RandomWeirdThings – Killing people on the beach with a jet](https://youtu.be/SYkwhTVu61E) (867K)
- [Mike The Goon – Ocean Beach shootout + 5-star escape](https://youtu.be/ey0qks0aQ-c) (805K)
- [Champs Network – Military tank, 6-star rampage](https://youtu.be/29lwRQFGb1k) (674K)
- [Dattrax – Tiger to Vice City Beach](https://youtu.be/3zM8MbOZXH4) (651K)
- [GameV – WW2 tank to Vaspucci Beach](https://youtu.be/-CK3R2XHZ0g) (319K)
- [Chaos with Mike – Vice Beach massacre](https://youtu.be/OGZ-rpyLuT0) (318K)
- [Fluxh – Sniping NPCs on the beach in silence](https://youtu.be/NmCjRzte9L4) (309K)
- [CaseyTooReal – Shot up a yacht party](https://youtu.be/a9jqfNmmFLk) (248K)
- [GameV – 6-star chase, Ocean Beach & military base](https://youtu.be/IRRkHoSqtr4) (228K)
- [Madd Trevor – Vice Beach tank rampage](https://youtu.be/mBLl6myJ-1Q) (227K)
- [LuxeDude – Free the bear on Vice Beach](https://youtu.be/1E_iSfYZRms) (155K)
- [Super PG – Beach takeover with a delivery truck](https://youtu.be/I0FggxQaf2M) (102K)
- [VonsPOV – Wrecked the beach](https://youtu.be/k7tJum2JpTg) (61K)
- [Hunter Universe – Vice Beach full massacre](https://youtu.be/ASQk9vpbgxA) (39K)
- [Naath Plays – Massive Vice Beach rampage](https://youtu.be/QSbXs-tCbL4) (23K)

### Crashes, ragdolls and physics
- [Red Arcade – GTA 6 Fails #7](https://youtu.be/mewsIHj4xmw) (1.5M)
- [COMEDY STYLE – GTA 6 vs 5 physics](https://youtu.be/a9HS0chLlc8) (622K)
- [Red Arcade – Car crashes get more brutal](https://youtu.be/jBxHExiL-AM) (514K)
- [ProScrood – Can a jet sink the cruise ship?](https://youtu.be/3WujZr0hiw8) (462K)
- [Botanko – NPC off a building](https://youtu.be/LymizCoBjBA) (283K)
- [DestructionNation – Cliff drops & ragdolls #4](https://youtu.be/kbWfiWoDgBY) (206K)
- [nothing_77 – Ragdoll compilation Vol. 1](https://youtu.be/GxaQmB9F0Ls) (105K)
- [Crash Army – Lucia parkour fails](https://youtu.be/gn3xRymfo1U) (107K)
- Streamers: [IShowSpeed throws an iguana at an NPC](https://youtu.be/_YAkBSyYKww) (163K) · [XpertThief free-roam stream with a beach rampage](https://youtu.be/xbxObXdx9fU) (303K)

**Cautions:**
- The 1M came from launch-day timing; the same clip now competes with everything above.
- Mass killing of civilians is the content most often age-restricted or pushed to fewer people. Funny chaos (tank, tiger, bear, delivery truck) usually does better.

## 8. Other topic sources (from the first search)

- **Clothing:** [Cowboy every major store](https://youtu.be/8z00mGGHpTo) · [DubStepZz shopping mall](https://youtu.be/ekMSlCuS-sY) 633K · [Based Piyush luxurious mall](https://youtu.be/TJL1Qj1jhNE) 774K · [Dattrax $498K shopping](https://youtu.be/zwu5vBuXRV0)
- **Salon:** [Grand Theft Guides every salon](https://youtu.be/KT1uJLZzpdA) · [BabyZone all Jason haircuts](https://youtu.be/NARD2aV5QXA) 230K · [Lootward 28 magazine styles](https://youtu.be/ChF6VvQDeSw)
- **Secrets:** [Arekkz 7 easter eggs](https://youtu.be/G3A6zixNogQ) · [MrDalekJD 50 easter eggs](https://youtu.be/zqeATur5aBE) 468K · [TheThirdMeteorite unmarked loot](https://youtu.be/B6RyC77bQ5s) · [Typical Gamer 1 h of secret places](https://youtu.be/EwIaWUF2j-8) 364K
- **Cars:** [Caspahz 22 secret cars](https://youtu.be/BFi48UNo5Q8) 472K · [CovertMF street racing cars](https://youtu.be/18PWqFgCQ4U) 196K · [Hazard 30 rare cars](https://youtu.be/J_omYKQAd6E)
- **Fishing:** [Trofees every fish](https://youtu.be/gRNopANM2F8) · [IGN fishing guide](https://youtu.be/E11Ic5s14-0) · [Grand Theft Guides all 35 fish](https://youtu.be/n93WTwzm6yo)

## 9. ⭐ Idea 4: Our own voice instead of the computer narrator

- **The idea:** use the user's own recorded voice as the narrator, instead of the macOS `say` voice in `gtc/commentary.py`.
- **Why it's strong:** a real person's voiceover is one of the things Meta lists as making a reel original, and the computer voice sounds like every other clip page.
- **To work out later:** how to record it (phone voice memo per clip, or one session for several clips), and how the bot gets the audio and lines it up.

## 10. ⭐ Idea 5: "Looks like real life" realism walks

The user's examples:
- [Tricky Guy – Ocean Beach looks like REAL LIFE (4K 60FPS)](https://youtu.be/IpautGTJrQQ): 24 min, 91K, 19 Nov
- [ShadowSeven – Beach walk, ultra realistic graphics](https://youtu.be/EA1qX6amjq8): 9 min, 84K, 19 Nov

Both are a slow walk with no commentary, showing the ocean, light, reflections and crowds. The hook is "you won't believe this is a game".

### Tricky Guy's "Looks like real life" series (a ready-made template: one activity per video)
- [Train journey](https://youtu.be/xNzJxSu0VWY) (455K) · [Train journey 2](https://youtu.be/w7AVV1R7qsk) (67K)
- [First-person truck driving](https://youtu.be/93AyCRiHaj0) (68K)
- [Metro](https://youtu.be/Rqy5Z42wC0c) (33K)
- [Taxi ride](https://youtu.be/LTvM7VD5sns) (25K)
- [Farming](https://youtu.be/2EhRYMqpR1U) (22K)

### Other realism walks
- [Dattrax – Most realistic beach](https://youtu.be/i_ctNQMWlso) (894K)
- [DubStepZz – Ray tracing looks incredible](https://youtu.be/8zpkGW2DGCo) (1.0M)
- [Dr Mod – Explored every remote island](https://youtu.be/0ikb_l7H47Y) (907K)
- [TBAG – The ridiculous realism of GTA 6](https://youtu.be/l6viJCimpS4) (652K)
- [Munoa – Relaxing walk in the forest, realistic NPCs](https://youtu.be/1C2o0m3VYPU) (463K)
- [MELOO – Driving around the full map](https://youtu.be/6bLZ0CnG-XA) (302K)
- [NuklearNikolai – Exploring the entire map](https://youtu.be/SZ0z2vA7iyw) (298K)
- [The Outlaw – The absurd realism of GTA 6](https://youtu.be/favg0nbsbxo) (136K)
- [RDTL – Exploring the Leonida Keys](https://youtu.be/FmVbNEyLRdY) (59K)
- [Lootward – Ocean Beach day & night](https://youtu.be/uf6dkj75cng) (57K)
- [GRIZZLY BEAR – Deep forest, no commentary](https://youtu.be/5bBIdCbIgsY) (54K)
- [DavidGTA – Walking on the beach](https://youtu.be/a2ERJU8Y9Zc) (39K)
- [iFrox – Lucia walking at the beach](https://youtu.be/JClyr4T4H9A) (61K, a 7-second clip)

### A related idea: GTA 6 vs real-life Miami/Florida
- [Tropical Games – 50+ Florida locations compared](https://youtu.be/mcF3UXFo7Qc) (414K)
- [TmarTn2 – Rockstar transformed Miami into Vice City](https://youtu.be/kLhrEwTTmqc) (1.4M)
- [TGG – GTA 6 vs real life, visiting trailer locations](https://youtu.be/X4_XHp4oRBg) (336K) · [Visiting GTA 6 locations in real life](https://youtu.be/x85te8i3vYg) (328K)
- [Jonny Costa – How close is GTA VI to real Miami?](https://youtu.be/3MoK91IrG3I) (267K)
- [steak – Explored GTA 6 in real life](https://youtu.be/U-B9sYl0ikE) (246K)
- [Joel Franco – Visited Key Lento in real life](https://youtu.be/7ovzMRKKz-c) (615K) · [Miami local plays](https://youtu.be/w9s9ohfzHnM) (101K)
- [Sanflix – GTA 6 vs real life locations](https://youtu.be/dV2EjK0hZMc) (153K)
- [CBS Miami – Vice City vs real Miami](https://youtu.be/iY_wymU8DkQ) (14K)

The bot already makes "real life vs GTA 6" image posts (`gtc/stills.py`, `reallife` pool: a free Florida photo above a Rockstar screenshot), so this could become a reel version later.

**Watch out:** several "DLSS 5 / RTX 5090 / PS5 + PC" videos (GeForce Arena, Immersive Realistic Gameplay, Champs Network "DLSS 5", HR-ZN, Ben Geskin "concept") may be modded or fan-made, not the real game. Don't use them as "real gameplay".

## 11. ⭐ Idea 6: Extreme weather (hurricanes, storms, floods)

The example: [GameV – INSANE GTA 6 HURRICANE GAMEPLAY, how to trigger it](https://youtu.be/PxOJunzxwkc): 16:28, 4K PS5 Pro, **1.08M views**, 7.4K likes, 23 Nov, not age-restricted. Strong wind, heavy rain, beach umbrellas flying, huge waves on the sunny beach. It's also a guide: you unlock hurricane weather through Freddie's secret bunker.

Two angles in one: **spectacle** (the storm hitting the beach, perfect with music or our voice) and **how-to** ("how to unlock hurricanes", the guide format that did well in the saved reels).

### Hurricanes and storms (gameplay)
- [TmarTn2 – Hurricane gameplay, how to spawn severe weather](https://youtu.be/g2Z39gr_b1I) 534K
- [Hollow – Unlocked the secret hurricane weather](https://youtu.be/DF8fJVGaUPs) 448K
- [Rifle Gaming – Why you need to drain the water](https://youtu.be/aw6Z-pp16sA) 266K · [The real reason (part 2)](https://youtu.be/Xkuh6-GQeT4) 72K (flooding)
- [HJDoogan – The weather is insane (new update)](https://youtu.be/9FZ48oElALc) 167K
- [Abyss Breakdown – Rain approaching Vice City Beach](https://youtu.be/Gu4DMCA8F0w) 126K
- [Avxry – Hurricane easter egg, "apocalypse" weather](https://youtu.be/YU1oRI1Xqd4) 89K
- [NIKPIG – Flying into a hurricane](https://youtu.be/GFUsibiVmpw) 49K
- [Perkovic – Surviving a hurricane in a kayak](https://youtu.be/2T20-jbHvNM) 44K
- [GameV – Leonida Keys at night in heavy rain](https://youtu.be/KAvFmhVWPgE) 27K · [Hurricane + rare outfit](https://youtu.be/KD6s5rhfE_k) 26K
- [JumpmanGerm – Exploring the hurricane on the beach](https://youtu.be/K5uAk5tZ_G4) 26K
- [MrBossFTW – Weather 99.9% have never seen](https://youtu.be/VT-C7pfDHTk) 26K
- [GAMING Benchmarks – Supercell thunderstorm](https://youtu.be/ZeE-zqf1ZHU) 14K
- [GuidingLight – Thunderstorm, rain & lightning](https://youtu.be/4DjL9v1zJ5w) 12K · [Rain gameplay](https://youtu.be/gjhpkStshdA) 51K
- [Birdalz – 10 min thunderstorm night drive](https://youtu.be/ocxz-K64vio) · [BlkOrca – Night drive in heavy rain & storm](https://youtu.be/AjeV7hSgEGs)
- Long ambience: [DayDream – Rainy night walk (6 h)](https://youtu.be/HQvJ-AIxOz4) · [Atmosphere Atelier – Tropical thunderstorm (4 h)](https://youtu.be/C3Q1URQxem0)

### How to unlock hurricanes (guide angle)
- [IGN – How to trigger a hurricane](https://youtu.be/8_NJKbabBM0) 257K
- [MrDalekJD – Unlock hurricane weather, secret easter egg](https://youtu.be/xZRVqsgJbRY) 194K
- [GTAnt – Hidden Freddie bunker mission](https://youtu.be/3FTawKiy0PI) 175K (1:49)
- [MrBossFTW – Fix your weather + unlock hurricanes](https://youtu.be/KN2Yquef0H0) 142K
- [Tristan – Full easter egg guide + free G-Wagon](https://youtu.be/EwogJe8XPdA) 103K
- [Shirrako – How to unlock hurricane weather](https://youtu.be/jmrPEt6MYik) 71K
- [WantedGator – Hurricanes are locked until you do this](https://youtu.be/f0hqlYVByyk) 63K
- [Jay Dunna – Freddie's secret bunker guide](https://youtu.be/FUYuWqYZrqU) 44K
- [NoobBlox – Freddie's bunker, trigger a hurricane](https://youtu.be/d9qM0V4WQwY) 40K
- Explainers: [GTA MANIA – Extreme weather system explained](https://youtu.be/Drhsr1DQqec) 76K · [Glooby – Massive weather update](https://youtu.be/DGXaV7dwtwA) 92K · [Felonism – Inside the weather system](https://youtu.be/9bOz_2gVDtg) 20K

**Leave out:**
- **"Tornado leak" / "tsunami update" Shorts** (GTA 6 UPDATES, GG Gaming Auto): rumours, not real gameplay.
- **Tsunami / "Flooded Los Santos" videos** (Swixtor, FANTIZ, Khatarnak Ishan): GTA 5 or mods.
- **"Flower In A Hurricane" by Justice:** the GTA VI theme song is a licensed track. Don't put it on our reels; use Instagram's in-app music instead.

## 12. ⭐ Idea 7: Meme overlay edits ("BEST Lucia Build", NBA 2K parody)

The example: [ry.buckets reel](https://www.instagram.com/reel/DgTX13tB2qg/), in our saved reels. Caption "Cap breaking recoil is ode. 😭", sound "AEAO (Slowed)". 35 s, 3,322 likes, 245 comments, **2,016 shares**.
- **What it is:** Lucia in a bikini on a street basketball court. The text says "BEST Lucia Build in GTA 6" with **NBA 2K-style attribute meters** on the side ("MIDDY 95", "3 POINTER 88", "STEAL 93", "BALL HANDLE 96") as she shoots. In the middle there's a gun shot with recoil (the "cap breaking recoil" joke).
- **The joke:** in NBA 2K you make a "build" with stats, so the reel rates Lucia like a 2K player. It's riding the [NBA 2K27 x GTA 6 crossover trailer](https://youtu.be/0e746-1G_sE) (3.8M).
- **Why it's the most useful example so far:** the creator added **their own graphics** (meters, labels, a meme format) on top of the footage. That's the kind of edit Meta counts as original, and our bot can already draw overlays (`gtc/brand.py`).
- **Watch out:** the camera stays low and behind her a lot, which is suggestive framing and means less reach. The meme works just as well with Jason or with a wider angle.

**More meme-overlay formats to try:** 2K/FIFA player cards and "builds" for any character, RPG-style stat bars, rating scales ("rate the fit /10"), sports-commentary graphics, a "loading… skill unlocked" HUD.

### Basketball / sports sources
- [Zach 2K – I tested everything basketball in GTA 6](https://youtu.be/ua1gDfOBgpY) 430K
- [daModder100 – Basketball gameplay is insane (court location)](https://youtu.be/49H89ZCi3c0) 272K
- [Caylus Games – I played every sport](https://youtu.be/x3HmULCbMcg) 260K
- [SOFTDRINKTV – Ranking every sport](https://youtu.be/WbgCAySlfQ8) 247K
- [Kenny Petrovic – Robbing a store with a basketball](https://youtu.be/3NvXqR48QXM) 562K
- [JumpmanGerm – Playing basketball](https://youtu.be/Lm9aPuGZXJM) 68K
- [Game Guides – All 100 basketball hoop locations](https://youtu.be/XWirPIPiDS4) 32K (46 min)
- [DubStepZz – Mini golf, 4K (1 h 15 min)](https://youtu.be/pPXDj3AObCk) 13K
- [Throneful – Basketball free roam 4K](https://youtu.be/zTgym-v3a2k) 7K
- [Fusion Gaming – Street basketball in the hood 4K HDR](https://youtu.be/Fs2XzOG0Yew)
- [Vice City Standard – Tennis minigame](https://youtu.be/019426cCR70)
- Basketball at NPCs: see idea 2 (the 1M saved reel).

# 📅 DAILY POSTING PLAN (user, 9 Dec)

**Right now: Facebook and Instagram posting is paused.**
- The bot only uploads to YouTube by itself (`platforms: ["yt"]` in `config/settings.yaml`).
- Facebook and Instagram were only ever posted by hand from the meta-pack (`python -m gtc meta-pack` → Meta Business Suite), so pausing means: **don't schedule anything new from the meta-pack**.
- **Cancel any posts already scheduled in Meta Business Suite** (by hand, in the app).
- YouTube keeps posting as now.

**When the new layouts are ready, 5 videos a day:**

| Type | Per day | YouTube | Facebook | Instagram |
|---|---|---|---|---|
| Streamer clips (Layout 9: bubble or card, streamer voice) | **2** | ✅ | ✅ | ❌ never |
| New-layout videos (Layouts 1–8, 10, 11: non-streamer footage, our voice/text/music) | **3** | ✅ | ✅ | ✅ |
| **Total per platform** | | **5** | **5** | **3** |

**Times:**
- **Facebook:** the 4 current slots (03:30 · 07:30 · 17:30 · 23:30 IST) **plus the extra 5th video at about 13:00 IST** (noon).
- **YouTube:** ✅ 5 slots (03:30 · 07:30 · **13:00** · 17:30 · 23:30 IST), the same as Facebook (user confirmed 9 Dec).
- **Instagram:** ✅ 3 a day at **08:00 · 13:00 · 18:30 IST** (user, 9 Dec), only the new-layout videos. When built, `posting.ig_times` changes to `["08:00", "13:00", "18:30"]`.
- The 2 streamer clips should take the slots their audience watches (e.g. Indian streamer → 17:30 IST).

**To build later** (still the old plan in `config/settings.yaml` on 10 Dec: 4 slots, `ig_times` 08:00 / 12:00 / 18:30 / 22:00, `ig_max_per_day` 4):
- Slots: add 13:00 for YouTube and Facebook (`schedule.slots`, `fb_times`); `max_clips_per_day` 4 → 5.
- Split the daily quota: 2 stream clips + 3 new-layout videos.
- Instagram: `ig_times` → `["08:00", "13:00", "18:30"]`, `ig_max_per_day` 3, and `ig_picks` only takes new-layout videos.
- The streamer finder is off (10 Dec), so the 2 streamer clips a day need it switched back on first.

# 🛠 BUILD STATUS (10 Dec)

**Rules for every render (user, 9 Dec):**
- **No Follow pop-up** (removed: it caused stuck renders and used a lot of CPU/GPU).
- **No end card.** Instead every reel **loops seamlessly**: its last 0.5 s dissolve into the first frames, picture and sound (`video.loop_fade` in settings). Comparisons loop after they're joined.
- **Length 30–40 s** for all reels (streamer clips `moments.min_seconds` 31 / `max_seconds` 40; comparisons 3 × 12 s; Mandy/Vicki singles 35 s).
- **Resolution: 1080p for every layout** (user, 9 Dec: "this quality okay, render all in 1080p"). ~4× faster than 4K; Instagram/Facebook show 1080p anyway; YouTube gets the 4K upscale. The desk rooms are still processed from the full 4K phone frames (warped at 2× and shrunk) so they stay sharp.

| Layout | Status | Code |
|---|---|---|
| 1 Desk / monitor | ✅ final | `gtc/desk.py`. Rooms are the user's own phone clips (IMG_4854 → room_a, IMG_4855 → room_b), locked to the green screen, 1080p. Add rooms with `python -m gtc desk-footage <video>` |
| 2 Full-screen aesthetic | ✅ final | `gtc/aesthetic.py`. 9:16 crop centred on the player character (Claude finds it once per clip), one Didot Italic title, game sound at 35 %, 1080p |
| 3 Guide card + voice captions | ✅ final | `gtc/guide.py`. Title card with one cyan word, 4:3 window, our narrator + box subtitles, badge |
| 4 Fast find | ✅ final | `gtc/fastfind.py`. Full-screen subject crop, 2-line title (white + pink), one key word at a time (yellow/cyan), 📍 location card for the last 6 s, our narrator |
| 5 Labelled showcase | ✅ final | `gtc/showcase.py`. Full-screen subject crop, small title, labels (yellow part + white item, dot toward the body) pop in as our narrator reads them and stay; game drops to 30 % while the narrator talks |
| 6 Voice-led story guide | ✅ final | `gtc/story.py`. 4:5 window between black bands, no title, our narrator + phrase-aware 1-3 word white captions, ends on a question that loops into the hook; game at 30 % under the voice |
| 7 Music-only numbered list | ✅ final | `gtc/listicle.py`. 1080×1080 square between black bands, silent (music added on upload), plain lowercase Helvetica Neue text: the title in the middle of the video first, then each item + "part N+1 tomorrow?" just above the video; `join()` makes one source from a clip per item |
| 9 Streamer clip | ✅ live in the bot | `gtc/edit.py` + `gtc/render.py`. Only two looks (user, 9 Dec): **bubble** (big bold heading, full gameplay, facecam in a small box) for gameplay moments, **card** (header, gameplay, face underneath + captions) for everything else. Streamer voice and game sound kept. YouTube/Facebook only |
| 8 Glitch guide + pixel censor | ✅ final — **use only when necessary** (user, 9 Dec): only for clips that really need the censor (the Lucia glitch videos), never as a default layout | `gtc/glitch.py`. 4:5 window on a blurred, darker copy of itself, 2-line title (yellow + pink), our badge (never the GTA VI logo), our narrator + 1-2 word captions, game at 30 % under the voice. Censor spans (fixed or keyframed boxes, source-frame fractions, +15 % pad, or full frame) pixelate the source before anything else, so the blurred fill is censored too. `check_sheet()` = every 0.5 s of the finished reel with timestamps, for the by-eye check before posting |
| 10 Chaos square (NPC carry/push/throw into the water) | ✅ final | `gtc/chaos.py`. Reference: byrd1988ofc carry-and-throw reel (DgfGhRGB70i). 1080×1080 square between black bands, optional hook line just above the video, **nothing on the video** (user, 9 Dec: no badge pill, no HUD pixel block; both can be switched on per reel with `badge` / `hide`), zoom punch at the throw (`punch_at`), game sound kept (chaos = game sound). Sample footage: GamerXPAT "Pushing NPCs into Water (All Animations)" youtu.be/3Gf5PimkSak, first minute → data/samples/npc_water_4k.mp4 (1080p) |
| 11 Clean window (silent, for trending music) | ✅ final | `gtc/clean.py`. Layout 6's 4:5 window between black bands, centred on the player, **no text and no sound** (user, 9 Dec): the trending song is added in the Instagram app on upload; the post's caption carries the words. For drives, walks, sunsets, vibes |


**Preview videos and per-layout notes:** `layouts/layout_N/` (see `layouts/README.md`).

**Sources for the new layouts must be SDR** (HDR looks washed out; the renderer refuses it). 4K gameplay looks sharpest; the bot's downloader currently takes 1080p max, to change when the source pipeline for these layouts is built.

# LAYOUTS (one per video type, user gives them one by one)

## 📋 Layout summary (11 layouts, all final, 10 Dec)

| # | Layout | Look | Sound | Use for | Platforms |
|---|---|---|---|---|---|
| 1 | **Desk / monitor setup** | Gameplay warped onto the monitor in the user's own gaming-room clips (room_a / room_b), rounded corners, faint glow | Music on upload (narrator for guides) | **Landscape gameplay with no streamer**: walkthroughs, free roam, walks, NPC, weather | IG · YT · FB |
| 2 | **Full-screen aesthetic** | 9:16 crop centred on the player, one small Didot Italic title ("Lucia in GTA 6 🎀") | Game quiet (35 %) + music on upload | Vibes, beach, fashion, swimwear, "looks like real life" walks | IG · YT · FB |
| 3 | **Guide card + voice captions** | 1.5 s full-screen hook, then black card: title with one cyan word, 4:3 window, pink-box subtitles, our badge | Our narrator, game ducked | Step-by-step guides (outfits, stores, unlocks) | IG · YT · FB |
| 4 | **Fast find** | Full screen, 2-line title (white + pink), one big key word at a time (yellow/cyan), 📍 location card for the last 6 s | Our narrator, game ducked | Secrets, easter eggs, hidden items, free cars, map spots | IG · YT · FB |
| 5 | **Labelled showcase** | Full screen, small title, labels (yellow part + white item) pop in beside the body as they're read and stay | Our narrator, game 30 % | Outfits, tattoos, car mods, loadouts, build stats | IG · YT · FB |
| 6 | **Voice-led story guide** | 4:5 window between black bands, no title, phrase-aware 1–3 word white captions, ends on a looping question | Our narrator, game 30 % | "How to get X" with steps + payoff | IG · YT · FB |
| 7 | **Music-only numbered list** | 1080×1080 square, plain lowercase text: title in the middle first, then items + "part N+1 tomorrow?" just above the video | **Silent**, music on upload | Top-3/5 lists, run as a daily series | IG · YT · FB |
| 8 | **Glitch guide + pixel censor** | 4:5 window on a blurred copy, 2-line title (yellow + pink), 1–2 word captions, our badge, heavy pixel mosaic on marked boxes | Our narrator, game 30 % | **Only when necessary**: Lucia topless glitch clips | **YT first**, IG only after the limit lifts |
| 9 | **Streamer clip** (existing) | **Bubble** (big heading, full gameplay, small facecam box) or **card** (header, gameplay, face underneath + captions) | Streamer voice + game, everything kept | Streamer moments | **YT · FB only, never IG** |
| 10 | **Chaos square** | 1080×1080 square, hook line above, nothing on the video, zoom punch on the throw | Game sound (+ music optional) | NPC pushes / carry & throw into the water, pranks | IG · YT · FB |
| 11 | **Clean window** | Layout 6's 4:5 window between black bands, no text at all | **Silent**, trending music on upload | Drives, walks, sunsets, vibes | IG · YT · FB |

**Rules for all layouts:**
- **Footage:** non-streamer gameplay, or streams with the face cropped out (never blurred). Skip any part where a crop can't remove the face.
- **Sound by situation:** guide = our narrator (game ducked to 30 %) · vibes = music (Layouts 2, 7, 11) · chaos = game sound (Layout 10) · reaction = stream clip (Layout 9).
- **Branding:** our own badge, never the GTA VI logo.
- **Censoring:** bikini and back views OK; front views get a heavy pixel mosaic, checked by eye on every reel.
- **Music:** added in the Instagram app; on YouTube/Facebook only music we're allowed to use.
- **No pitch-shifting** or other tricks to get past the platforms' matching.

**Which idea goes in which layout:**
- Beach / vibes / drives / sunsets → 2 or 11 (or 1 for landscape footage)
- Secret find → 4 or 6
- Tattoos / outfits → 5
- Top cars / lists → 7
- Guides → 3 or 6
- NPC chaos (pushes, throws) → 10 · weather → 1 or 2 with game sound
- Glitch → 8, only when the censor is really needed
- Streamer reactions → 9 (bubble or card)

**Full details for each layout follow below.**

## Layout 1: "Desk / monitor setup" (gameplay shown on a screen in a gaming room)

> ✅ **Final, as built:** the gameplay goes onto the monitor in the **user's own phone clips** of a gaming room (room_a, room_b; green screen locked and stabilised), not stock footage. Rounded corners, faint glow, kept sharp. Notes + preview: `layouts/layout_1/`.

**Examples (both in our saved reels):**
1. [devil_game02 – "$70000 Secret Location 📍"](https://www.instagram.com/reel/DgrY51MvqTc/): 55 s, 1,034 likes, **1,426 shares**, sound Hans Zimmer "S.T.A.Y.".
   - **Top ~⅔:** the gameplay, as if filmed on a monitor (black bezel), with a small text label ("$70000 in Secret shop").
   - **Bottom ~⅓:** a glowing **RGB gaming keyboard**, the same shot the whole time.
   - It shows a guide: walk into the shop → a notes screen with the clue → the map with the location circled (Lake Tallaloo) → inside the house.
2. [oledgamer (collab with gamesngadget.co) – "GTA 6 really topped RDR 2 ??"](https://www.instagram.com/reel/DgrnZFRM7_q/): 13 s, 3,379 likes, 169 comments, 535 shares, sound "MONTAGEM AMBRA".
   - **A dark gaming room** in one still shot: posters on the wall, a wide monitor in the middle, a desk and keyboard below with a red glow.
   - **The gameplay plays on the monitor** (Lucia in the swamp at sunset), with a bold caption at the top of the screen: "GTA 6 REALLY SURPASSED RDR2?".
   - Short, a vibe plus a question to start comments.

**✅ Decision (user, 9 Dec):** use this layout for **landscape (16:9) gameplay with no streamer**: full walkthroughs, free roam, walks, NPC videos, weather, guides. Clips with a streamer's facecam keep the existing layouts.

**Why it works:** it feels like "a real gamer showing you their screen", not a repost. The room is a fixed frame for the brand, and the question or label drives comments.

**How we'd build it:**
1. A stock clip of a desk/room with a **green-screen monitor or TV**, looped for the reel's length.
2. Key out the green and put our gameplay into the screen (ffmpeg `chromakey` + `scale`/`perspective` for angled screens).
3. Add a slight darken and glare so it looks like a real screen.
4. Our text on top of the screen (like reel 2) or under it.
5. For the reel 1 look: gameplay on top, plus a vertical keyboard clip as the bottom third.

**Free stock footage (Pixabay: free for commercial use, no credit needed; we already have a Pixabay key in `.env`):**
| Use | Clip | Length / size |
|---|---|---|
| Monitor with green screen on a desk | [60668 – desktop monitor, green screen, wooden desk](https://pixabay.com/videos/id-60668/) | 44 s, 4K |
| Monitor with green screen + keyboard/mouse | [77985 – monitor, green screen, keyboard, mouse, desk](https://pixabay.com/videos/id-77985/) | 44 s, 4K |
| Monitor mock-up | [153521 – computer monitor mock-up, office](https://pixabay.com/videos/id-153521/) | 30 s, 4K |
| Monitor + laptop, green screen | [90783](https://pixabay.com/videos/id-90783/) | 7 s, 4K |
| TV in a living room, green screen | [154511](https://pixabay.com/videos/id-154511/) · [154509](https://pixabay.com/videos/id-154509/) · [154510](https://pixabay.com/videos/id-154510/) · [164159](https://pixabay.com/videos/id-164159/) · [164155](https://pixabay.com/videos/id-164155/) | 9–10 s, 4K |
| TV on a wall, green screen | [181872 – TV living room](https://pixabay.com/videos/id-181872/) | 30 s, 1080p |
| RGB gaming setup, ultrawide monitor (screen not green, needs a corner pin) | [265236](https://pixabay.com/videos/id-265236/) | 10 s, 4K |
| Streaming / e-sports setup | [338954](https://pixabay.com/videos/id-338954/) | 8 s, 4K |
| **Vertical** gaming keyboard (bottom-third for the reel 1 look) | [180776 – keyboard, typing, gaming](https://pixabay.com/videos/id-180776/) | 13 s, 2160×4096 |
| Gamer at a monitor | [69856](https://pixabay.com/videos/id-69856/) · [69861](https://pixabay.com/videos/id-69861/) | 39 s / 30 s |
| Game room with lights | [129836](https://pixabay.com/videos/id-129836/) | 58 s |

More options: Pexels ("gaming setup", "green screen monitor"; free, no credit needed), or **design our own room** as a still image in our neon brand style, which makes the frame 100% ours.

**Note:** a monitor frame alone counts as framing, a "minor edit", for Instagram's originality check. It works best together with our own text (label/question), our voice, or the guide steps, like reel 1.

## Layout 2: "Full-screen aesthetic" (vertical crop + one small fixed title)

> ✅ **Final, as built:** crop centred on the player (Claude finds the character), one Didot Italic title, game sound kept quiet at 35 % under the music added on upload. Notes + preview: `layouts/layout_2/`.

**Example:** [eubrunoandrad – "Ela de Porsche rosa🤧🩷🎀"](https://www.instagram.com/reel/DgFkctlsoY_/) (in our saved reels). 23 s, **70.3K likes, 633 comments, 11.9K shares**, sound Tate McRae "Housewife".
- **Full screen, 9:16,** sharp (1440×2560). The gameplay fills the whole phone screen; the game's own small HUD (minimap/distance) is left in at the top.
- **One small, elegant title** fixed at the top centre for the whole reel: "Lucia in GTA 6" in a thin script/serif font with a 🎀 bow under it. Nothing else on screen: no captions, no logo, no handle.
- **Content:** a "day in the life" vlog. Lucia in a black outfit, walks to her pink Porsche, drives through Vice City, parks, walks to a café. Calm, pretty, set to a trending pop song.
- **How the crop works:** GTA is third-person, so Lucia is almost always in the middle of the frame. A **centre crop** of 16:9 4K footage to 9:16 keeps her in view, with no tracking needed. Start from 4K sources so the crop stays sharp.

**Use it for:** vibes / beach / fashion / swimwear / "looks like real life" walks (ideas 1 and 5, fashion). The title is our brand slot: one short line in our own font ("Lucia in GTA 6 🎀", "Vice Beach at sunset 🌴").

## Layout 3: "Guide card with voice captions" (title on top, gameplay window, word-by-word subtitles)

> ✅ **Final, as built:** our badge replaces the GTA VI logo; our narrator with pink-box subtitles. Notes + preview: `layouts/layout_3/`.

**Example:** [maverickgaming_yt – "GTA 6 SECRET MERMAID OUTFIT! 🧜‍♀️💙"](https://www.instagram.com/reel/DgkZhL4RuuK/) (in our saved reels). 25 s, 393 likes, sound Morgan Wallen "Last Thing You Need" (from the GTA VI album). The caption gives the store, the prices ($35 + $33) and the location.
- **First second is full screen** (the hook: the old man in matching swim shorts), then it switches to the card.
- **Black page.** At the top, a bold title "MATCHING **MERMAID** OUTFIT" with one key word in colour (blue), and the GTA VI logo under it.
- **Middle:** the gameplay in a large window (close to 4:3, wider than tall).
- **Word-by-word subtitles** of the narrator, white text on a purple highlight box, at the bottom of the gameplay window ("In GTA 6," "And the best part," "and find the Lost…", "matching outfits.").
- **Bottom:** a small channel badge (YouTube logo + "MAVERICKYT").
- **Content:** a step-by-step guide with a voiceover: what it is → map with the store → go inside → the two items → Jason & Lucia wearing them on the beach.

**Use it for:** guides and finds (secret cars, outfits, locations, hurricane unlock, tattoos), meaning the "how to get X" reels. Our narrator / your own voice goes into the word-by-word subtitles. It's close to our current "card" layout, but **fills the empty bottom**: a bigger gameplay window, subtitles, and our badge under it.

## Layout 4: "Fast find" (full screen + 2-line hook title + one-word captions + location card)

> ✅ **Final, as built:** as described, with our narrator for ~30 s and the 📍 card for the last 6 s (no map zoom). Notes + preview: `layouts/layout_4/`.

**Example:** [clippin_art – "Get too close to this dead whale in GTA 6 and… it BURSTS 💥🐋"](https://www.instagram.com/reel/DgQw9sTCEAe/) (in our saved reels). **Only 13 s.** **39.3K likes, 36.7K shares**, 78 comments, sound Travis Scott "Burn This Shit Down". Instagram shows an **"AI content"** label on it (probably the AI voice or edit); it didn't stop the reach. The caption gives the exact spot and a question, and credits the footage ("Gameplay: Postmode (YouTube)").
- **Full screen, 9:16.** The gameplay fills the screen; the game's thin HUD stays at the top.
- **A 2-line hook title,** fixed at the top for the whole reel, bold condensed font with a dark outline: line 1 white "THIS WHALE IN GTA 6", line 2 **pink** "IS A LOOT BOX".
- **One-word kinetic captions** in the lower middle, changing every ~2 s, in bright colours (yellow / cyan): "DEAD" → "BEACH" → "CLOSE" → "METEORITE" → "BEACH" → "GELLHORN". Big bold font, one word at a time, matching the narration.
- **Story in 13 s:** walk up to the dead whale at sunset → it bursts → a glowing meteorite on the sand → **the map** zooms in on the spot.
- **Location card at the end,** at the bottom under the map: "GELLHORN RACEWAY BEACH" (yellow) / "KELLY COUNTY · SOUTH-WEST SIDE" (white).

**Why it works:** the title says the whole payoff ("loot box"), it's very short so people rewatch, and the location card makes people **share and save it** (36.7K shares, almost as many as likes).

**✅ Decision (user, 9 Dec): use our own generated voice** for the narration in this layout.
- The bot already makes a voice (`gtc/commentary.py`, macOS `say`, "Zoe (Premium)"). A more human AI voice is an option later.
- **Syncing the one-word captions:** run Whisper (`mlx-whisper`, already installed) on our own voice track to get each word's time, then show the key words one at a time.
- Instagram may add an "AI content" label, as on clippin_art's reel. It didn't hurt their reach.

**Use it for:** secrets / easter eggs / free cars / hidden items / weather unlocks: any "find" with a place on the map. Our colours already fit (pink, cyan, yellow, white on dark). Our narrator or your voice says the one words.

## Layout 5: "Labelled showcase" (one character, labels pop up around them)

> ✅ **Final, as built:** labels pop in as our narrator reads them; the game drops to 30 % while the narrator talks (user). Notes + preview: `layouts/layout_5/`.

**Example:** [trendsettinqs – "BEST TATTOO SHOPS IN GTA 6🚨‼️"](https://www.instagram.com/reel/DgdxKtsvncl/) (in our saved reels). **Only 10.6 s.** **95.6K likes, 35.1K shares**, 4.9K reposts, 558 comments, sound Kodak Black "Walk" (no voice).
- **Full screen, 9:16.** Jason stands in the wardrobe mirror room, shirtless, slowly turning so every tattoo shows. A dark, moody room with soft lights.
- **Title at the top,** small and bold white: "BEST TATTOO SPOTS IN GTA 6" + a tiny emoji.
- **Labels pop in around his body** after ~2 s and stay, small white bold text, placed next to each body part like an infographic:
  - FACE & NECK – BLACK SPOT TATTOOS
  - CHEST – BLOOD SUGAR TATTOOS
  - BACK – INKCOMPLETE TATTOOS
  - LEFT / RIGHT ARM – LAYIN' INK, TWO PONYA, THE INKED MERMAID, CROSS MY HEART
  - LEFT / RIGHT HAND, LEFT / RIGHT LEG – …
- **Why it works:** all the useful info is in one frame, so people **pause, screenshot and save/share it** (35K shares). It's short, so it gets rewatched.

**✅ Decision (user, 9 Dec): our version adds our own generated voice + music.**
- The voice reads the labels quickly ("Face and neck: Black Spot. Chest: Blood Sugar…"), and each label pops in as it's said (Whisper word timing, as in Layout 4).
- Music: add it in the Instagram app (licensed library); keep the song low under the voice.

**Use it for:** anything that's a "list on one character or object": tattoos per body part, an outfit breakdown (top/bottom/shoes/where to buy + price), car mods, weapon loadouts, Lucia's/Jason's best looks, the "2K build" stats (Layout 7 idea). The labels are our own text, which helps originality.

## Layout 6: "Voice-led story guide" (no title, short centred captions, ends on a question)

> ✅ **Final, as built:** captions are split as phrases (never end on "the"/"in"/"and"); the game drops to 30 % under the voice. Notes + preview: `layouts/layout_6/`.

**Example:** [helloogaming – "Found a $1.2 million diamond Patek Philippe in GTA 6 💎"](https://www.instagram.com/reel/DgYBq_fDtTF/) (in our saved reels). 28 s. **The biggest numbers so far: 332K likes, 154K shares**, 5.3K reposts, 2.1K comments. Instagram shows an **"AI content"** label (AI voice) and reach was still huge. The caption ends with a question: "Would you wear this luxury watch?"
- **Big gameplay window in the middle** (about 4:5, a bit taller than square) with **black bands at the top and bottom**. No title, no logo, no handle.
- **Voiceover tells the whole thing** like a friend showing you a secret.
- **Captions: 1–3 words at a time, centred** on the gameplay, white bold with a black outline: "IN GTA 6" → "$1.2 MILLION" → "A COUCH" → "AND TAKE" → "TO GET UP" → "THE COUCH" → "THIS ONE?".
- **Structure:**
  1. Hook: the diamond watch close-up by 3 s, with "$1.2 MILLION"
  2. The steps: the mansion gate, inside to the couch, climb up and over the roof, onto the balcony, back to the couch
  3. The payoff: back to the watch, "THIS ONE?"
  The end flows into the start, so it **loops**.
- **Why it works:** the money number + luxury item in the first 3 s, a clear "you can do this too" path, it loops, and it ends on a question that drives comments.

**✅ Decision (user, 9 Dec): our version uses our own generated voice + this layout.**
- Captions are timed to our voice with Whisper (as in Layouts 4 and 5), 1–3 words at a time.
- End every reel with a short question that loops back to the hook.
- Our black bands can carry a very small brand handle (optional); the example uses none.

**Use it for:** "how to get X" with steps and a payoff: watches (34 locations = 34 reels), secret cars, money spots, hidden outfits, hurricane unlock, Freddie's bunker.

## Layout 7: "Music-only numbered list" (plain TikTok-style text, series "part N")

> ✅ **Final, as built:** a 1080×1080 square between black bands, exported **silent**; the title shows in the middle of the video first, then each item and "part N+1 tomorrow?" just above the video (user). Notes + preview: `layouts/layout_7/`.

**Example:** [stormtroopin5 – "Game of the year."](https://www.instagram.com/reel/DgcaQd7tlZv/) (in our saved reels). 18 s, **44.8K likes, 10.4K shares**, 999 reposts, 91 comments. Sound: DC3 "REMEMBER ME (A Minute)". The footage has an **"@respawn_edits" watermark**, so it's a repost of another editor's clip.
- **Square video (1:1, 1080×1080)**, shown with Instagram's own black space above and below.
- **Music only:** no game sound, no narrator.
- **Plain lowercase text** in the middle, TikTok's default style (white, thin shadow, small): "part 2: 3 free supercars most players missed".
- **Steps first, then a numbered reveal**, each with the real-life car in brackets:
  - a note with the garage code → typing it on the keypad → the garage door opens
  - "1. truffade thrax (bugatti divo)"
  - "2. pegassi toros (lamborghini urus)"
  - "3. pfister '88 comet (porsche 911)"
- **The end is a cliffhanger:** "part 3 tomorrow?" over the last car. It's a **series**, so people follow for the next part.
- **Why it works:** a fast, quiet, clean look; the "(real car name)" hook; numbered = easy to follow; "part N" builds followers.

**✅ Decision (user, 9 Dec): our version is video + music only. Game sound off, no narrator voice.**
- All info goes in our on-screen text; the music is added in the Instagram app.
- Always a series: "part 1 / part 2 …" plus "part 3 tomorrow?" at the end, posted on following days.
- Our own clips only, never another editor's watermarked edit.

**Use it for:** top-3 / top-5 lists (free supercars, hidden garages, best outfits, best spots, secret codes), and vibes reels where text isn't needed.

## Layout 8: "Glitch guide with pixel censor" (for the Lucia no-top glitch videos)

> ✅ **Final, as built — use only when necessary** (user): a 4:5 window on a blurred copy, censor boxes marked per clip (fixed or following), `check_sheet()` before every post. Notes + demo: `layouts/layout_8/`.

**Example:** [gta6ixgoat – "Lucia Outfit Glitch in GTA 6!👀"](https://www.instagram.com/reel/DgKbKd4s57c/) (in our saved reels). 94 s (long for a reel), 171 comments, sound "My Heart Will Go On" (Titanic, as a joke). The like count is hidden.
- **Full-screen vertical crop** of the gameplay; above and below it, a **blurred copy** of the same video fills the gap (no black).
- **A 2-line hook title at the top,** bold with a dark outline: "DO NOT TRY THIS" (yellow) / "**WITH LUCIA**" (pink-purple).
- **Word-by-word captions** in the lower middle, one or two words, bright cyan/white bold: "GTA 6" → "TRYING IT" → "OUTFIT 2" → "SWITCH" → "THIS SHOULD"… following the narrator's voice.
- **The GTA VI logo** sits fixed at the bottom centre.
- **Censoring:** **front views have a heavy pixel mosaic** over the chest (big blocks, follows her as she moves). **Back views are left uncensored** (bare back only). A body lying on the ground at the end is pixelated too.
- **Content = a step-by-step glitch guide:** the result first (hook) → clothes store → wardrobe menu → saved outfits → "Outfit 2" → switch (a glitch-style transition effect) → walk out → the result again.

**✅ Decision (user, 9 Dec): use this layout + our own narrator for the Lucia topless glitch videos.**

**Our rules for it:**
1. **Pixel mosaic (heavy, big blocks) on every frame where her chest shows from the front.** Back views stay as they are. One missed frame counts as nudity, so **check every reel by eye before posting.** The picture-based scene finder ("for later") can find the frames and give the box to pixelate.
2. **Use our own badge instead of the GTA VI logo:** our carousel rule is "never Rockstar's logo" (it's their trademark).
3. **Narrator + word captions** timed by Whisper (as in Layouts 4–6). Captions and voice talk about the **glitch steps**, not her body (our "style, not body" rule).
4. **Keep it shorter** than 94 s: about 30–45 s (result → steps → result).
5. **Post on YouTube first.** Instagram only after the account limit lifts, and expect less reach to non-followers (Meta treats censored nudity as "implied nudity").

### 📌 Source channel for Layout 8: StumpyGTA (user, 9 Dec — note only, not built yet)

**Channel:** [StumpyGTA (@StumpyisLIVE)](https://www.youtube.com/@StumpyisLIVE). The user's example: [LUCIA AND HER MOM GOT KIDNAPPED IN GTA 6!](https://www.youtube.com/watch?v=ABxVs2hEi8Y) (25 min, 1080p SDR, 6.4K views, 24 Nov, not age-restricted).

**The plan (user):** analyse the channel's GTA 6 videos, cut clips from them, and post them with **Layout 8 (pixel censor)**.

**What the channel posts:** almost all of its last 60 uploads are long (10–45 min) Lucia nudity-theme gameplay: "no panties / no underwear", "naked", "topless", strip clubs, nude parties, yacht parties. Biggest: yacht party 312K, bottomless-glitch tutorial 372K, topless nude party 269K, beach no-panties 246K. A few clean ones: free supercar guide (37K), key cloner (2.1K), infinite money (55K), richest player (157K), Mandy (12K), the kidnap mission (6.4K).

**✅ Picked (user, 10 Dec): his club, yacht party and nightlife videos** — 11 of them, listed first in `RESOURCES.md` section L (#481–491): 7 strip-club visits (hood club, "every strip club", tipping, live, $20,000 after a bank robbery), the yacht-party club, the topless strip club (Layout 8 + mosaic only), "richest player" and the pool-boy story. How to use them: the atmosphere (neon, crowds, the bar, money rain, the yacht, night driving); mosaic any topless dancer on every frame; skip lap dances and other sexual scenes; YouTube first. His "no panties / naked / nude party" yacht and party videos stay skipped.

**Our line still applies to every clip (agreed 9 Dec):**
- ✅ **Topless, front view** → only with Layout 8's heavy mosaic on every frame + `check_sheet()` by eye before posting. Titles with "topless": beach (anWBiFrohfM, 95K), strip club (7FOwxuAnyQA, 209K), nude party (kAnCJHrQdwI, 269K; only parts with no fully naked NPCs in view).
- ✅ **Back views, bikini, clothed** → no censor needed (or another layout).
- ❌ **Skip:** "no panties / no underwear / bottomless / naked" videos and nude-party parts with full nudity: outside the agreed line, a mosaic doesn't make them OK.
- ❌ Strip-club lap-dance / sexual-act scenes: skip (sexual content, not just nudity).
- Use only Layout 8 **when necessary** (the user's rule): clips that don't need the censor go to the normal layouts.

**To check when we build it:**
- Is there a facecam or streamer voice? The handle is "StumpyisLIVE", so some uploads may be streams with commentary. Our stream rule applies: crop a fixed facecam out (never blur), remove the streamer's voice, use our narrator.
- Download SDR, ≤1080p is fine (all output is 1080p).
- Post on **YouTube first**. Instagram only after the account limit lifts (censored nudity = "implied nudity", less reach). YouTube may age-restrict some.
- Re-uploading cut parts of one creator's videos is the same footage-ownership risk as before. Our narrator + layout + censor make it transformed, but credit the channel in the description.

## Layout 9 (existing): "Streamer clip" — bubble or card (YouTube / Facebook only)

**✅ Decision (user, 9 Dec): streamer clips use only TWO looks** (`gtc/edit.py` `title_style_for`):
1. **Bubble**: a big bold heading on top ("outline" style), full-screen gameplay, the streamer's facecam in a small box. For gameplay moments with a webcam. No word captions (the heading is the text).
2. **Card**: the "Grand Theft Clipper @handle" header with the heading, the gameplay, and the streamer's face underneath with big word captions. For reaction moments (split facecam), and for streams with no webcam (header + gameplay only).
The old rotation (label / plain / box title styles, the plain split) is gone. Clips already rendered and scheduled keep their old look; new renders follow this. Preview files: `layouts/layout_9/`.

**✅ Decision (user, 9 Dec): streamer clips go to Facebook and YouTube only, never Instagram.**
- This is the footage Instagram flagged as "doesn't belong to you", so it stays off Instagram.
- Instagram only gets the new layouts (1–8, 10, 11) made from non-streamer footage, with our own voice/text/music.
- **✅ Sound (user, 9 Dec):** stream clips keep **everything as it is**: the streamer's voice, the game sound, the face at the bottom. Nothing is removed (this is the reaction clip).
- When this is built: the meta-pack's Instagram picks (`ig_picks` in `gtc/publisher.py`) must skip every clip that has a streamer facecam or comes from the streamer watchlist.

## Layout 10: "Chaos square" (NPC pushes / carry & throw into the water)

> ✅ **Final (9 Dec).** Notes + preview: `layouts/layout_10/`.

**Example:** byrd1988ofc's carry-and-throw reel (DgfGhRGB70i, see Idea 2 → carry & throw): a square video between black bands, the GTA VI logo on top, no text, music. 1,760 shares, more than its likes.
- **Our version:** a 1080×1080 square centred on the player, an optional bold hook line just above the video ("nobody is safe near the water 💀"), a quick zoom punch on the throw, and the reel ends on the splash before it loops.
- **Nothing on the video** (user, 9 Dec): no badge pill, no HUD pixel block. Both can still be switched on per reel (`badge`, `hide`).
- **Sound:** game sound kept (chaos = game sound); music can go on top in the app.
- **Sample footage:** GamerXPAT "Pushing NPCs into Water (All Animations)" (youtu.be/3Gf5PimkSak), first minute.
- Framing tip: show a carry from the side or front-wide, not stuck on her backside (less reach for suggestive framing).

## Layout 11: "Clean window" (silent, for trending music)

> ✅ **Final (9 Dec).** Notes + preview: `layouts/layout_11/`.

- **What it is:** Layout 6's frame (a 4:5 gameplay window between black bands, centred on the player) with **no text and no sound** (user's choice: "no text at all").
- **Why:** to upload with a trending song added in the Instagram app; the post's own caption carries the words. On YouTube/Facebook, only music we're allowed to use.
- **Use it for:** drives, walks, sunsets, vibes.

## ✅ Rule (user, 9 Dec): streams as raw gameplay for the portrait layouts

When we make the **portrait / full-screen videos** (Layouts 2, 4, 6, 7, 8 etc.), we are **not clipping streams** (no streamer reactions). We can still use streams as a source of **gameplay only**:
- Take only the parts where **no streamer face is visible**: VTuber/no-facecam streamers (e.g. TheBurntPeanut), or moments when the facecam is hidden, or full-screen gameplay scenes.
- **If the streamer's face is visible, skip that part. Never blur it.**
- **✅ Sound (user, 9 Dec, replaces the earlier "keep the streamer's voice"): remove the streamer's voice and add our own sound, chosen by the situation:**

  | Situation in the video | Sound we use |
  |---|---|
  | Guide / find / "how to get X" (Layouts 3, 4, 6, 8) | **Our narrator** (game ducked to 30 %) + music low underneath |
  | Labelled showcase (Layout 5) | **Our narrator** reading the labels (game 30 %) + music low |
  | List (Layout 7) | **Silent** export, music added on upload |
  | Vibes / beach / walk / weather (Layouts 1, 2, 11) | **Music** (Layout 2 keeps the game ambience at 35 %; Layout 11 is silent) |
  | NPC chaos / funny action (Layout 10) | **Game sound** (the NPC reactions are the joke) + music low |
  | The streamer's reaction *is* the joke | That's a stream clip: use Layout 9 (YouTube/Facebook only), keep their voice |

  How: separate the game sound from the streamer's voice where possible (a voice/music separation model), or mute the stream audio and use only our sound. Music is added in the Instagram app; on YouTube/Facebook, only music we're allowed to use.
- **❌ Not doing: pitch-shifting the streamer's voice** (asked 9 Dec). Changing the voice so YouTube/Instagram don't match the streamer's audio is a way around their copyright/duplicate checks. If they catch it, it can mean strikes or account removal, which is worse than a plain repost. The voice stays as it is (quieter under our narrator/music is fine).
- How the bot can tell: it already finds the facecam (`layout.decide` / `find_webcam`), and the picture-based scene finder ("for later") can tag "facecam visible: yes/no" on every frame.
- **✅ Answered (user, 9 Dec):** if the facecam is a fixed corner box, **crop it out completely** (the bot's `clean_crop`); the face must not show at all, not even partly. Skip the part only when a crop can't remove it (e.g. a big or moving facecam, or a full-camera IRL shot).
- **Instagram caution:** even without the face, it's still the streamer's recording, so the "doesn't belong to you" risk stays. These suit YouTube/Facebook best; for Instagram, prefer the non-streamer sources.

## ⚠️ "Topless glitch" / swimwear: where the line is

The user suggested ([ShuffleGamer](https://youtu.be/2GQbJApXDQ8), [HOVGtv](https://youtu.be/DCzo--u8W-c)) "Lucia topless glitch" videos with our own voice over them. The user's point: they're already on YouTube, a back view is fine, and bikinis are allowed on Instagram.

**Checked on 9 Dec:**
- **YouTube:** ShuffleGamer (1.0M), GTA6WTB (1.1M) and DPJ (342K) are not age-restricted, so YouTube does allow some of these as long videos. HOVGtv's is age-restricted (sign-in needed). It varies by video.
- **OK:** bikini, swimwear, and a bare back with nothing shown from the front. These don't count as nudity on Instagram or YouTube.
- **Not OK:** anything showing the chest from the front. Instagram removes it even in games; that's the risk of the account being disabled, not just limited.
- **The catch even when allowed:** Instagram doesn't recommend "sexually suggestive" posts to non-followers, which is exactly the reach we're trying to win back. YouTube often age-restricts suggestive Shorts, and age-restricted Shorts get almost no feed reach.
- **Our own rule** (`commentary.py` WRITE_SYSTEM): Lucia and female characters get style and personality, never the body.

**Censored version (the user's example):** [Mr Lawrence – "NEW NO TOP Glitch (Lucia Topless Outfit)"](https://youtu.be/0N2YwyLOZ6w): 2:28, 4K, 378K views, 4.1K likes, 24 Nov, **not age-restricted**. A "CENSORED" bar covers the chest, from the front. The video is a how-to guide ("how to get the no top outfit"), with the big "NO TOP GLITCH" text and the GTA VI logo on the thumbnail. This shows YouTube accepts the censored front view.
- **On Instagram,** a censor bar usually stops removal for nudity, but Meta treats it as "implied nudity", which is sexually suggestive. It's allowed, but not recommended to non-followers.
- **If we censor it ourselves,** the bar has to cover every frame where the chest shows. One missed frame counts as nudity. Safest: use clips that are already censored or back-view only, and check each reel by eye before posting.

### Glitch videos (most are NOT censored, so we'd need our own bar)
- [GTA6WTB](https://youtu.be/82EqGLz49mo) 1.1M · [MrBossFTW](https://youtu.be/2K6iCDQlabQ) 1.0M · [ShuffleGamer](https://youtu.be/2GQbJApXDQ8) 1.0M · [DPJ](https://youtu.be/OIyROBcroVE) 342K · [Mercena](https://youtu.be/C-8pJ059OIk) 170K · [RoadBlockers](https://youtu.be/h_xvC0K7XXs) 148K · [Mercena new](https://youtu.be/89UYs8aHA_o) 111K · [PajamaBoy](https://youtu.be/3cTRbzVMr6g) 97K · [LEROY](https://youtu.be/S88aWrD3a1o) 59K · [LokiX9](https://youtu.be/TyKDiF4o2Ng) 59K · [Stream With Me](https://youtu.be/rTYcChsnXhs) 23K
- **Included (user's call, 9 Dec):** [ShuffleGamer – Topless & Bottomless](https://youtu.be/2GQbJApXDQ8) (1.0M). The user watched it: the title is clickbait, and the video is clean (back view only; it's on YouTube with no age restriction). Same rule as the rest: check each reel by eye before posting.
- **Discarded:** [Soiscool Mec – completely naked](https://youtu.be/9gA9_1zW_qk), [Mercena – no clothes at all](https://youtu.be/wW1qZi-0TYw), [FiggleJizz – Jason bottomless (patched)](https://youtu.be/KscZOad3up0).

### Swimwear and outfits (safe, with no censoring needed)
- [Arekkz – 16 stores (bikinis & outfits)](https://youtu.be/pBXkXR-XQ8w) 858K
- [Mute – Lucia's best outfits](https://youtu.be/SO_JLt1pJNg) 238K
- [Zanar – Lucia trying all clothes in a store](https://youtu.be/PGETcspL2j0) 216K
- [SNIR – 11 stores (Nike, bikini, salons)](https://youtu.be/kh9UfoADSRU) 188K
- [EPICTREASURE – Lucia store: bikinis, pink denim, Ocean Beach](https://youtu.be/aAkWF-yVktw) 177K
- [Grand Theft Guides – 35 best outfits](https://youtu.be/nI65gzNjVC4) 128K
- [TJRH – 5 best outfit glitches](https://youtu.be/Gbt0tYewKHg) 57K
- [HAUNTING – Best Lucia outfits](https://youtu.be/YaRlTBiXeRU) 59K
- [AlphaZin – Where to buy a bikini for Lucia](https://youtu.be/BfdPqwjJxnw) 23K
- [LaazrGaming – All swimwear items & stores](https://youtu.be/Qaiu1AjDKD8) 23K

### Playing in swimwear (gameplay in a swimsuit, not store tours)
- **Story / romance scenes at the beach:**
  - [Dan Allen – Jason & Lucia's V Hotel max-level romance & beach date](https://youtu.be/rhMQifrFlzc) 553K
  - [Dan Allen – Jason becomes a pool boy & Lucia gets jealous](https://youtu.be/IXiv-Ub7Hzg) 239K
  - [Rubhen925 – Jason takes Lucia on a beach date](https://youtu.be/97KgU6TvfYY) 219K
  - [Apex Films – Lucia bikini, yacht makeover & romance scenes](https://youtu.be/uJdbwRLoTjw) 87K
- **Free roam in swimwear:**
  - [klaw – Lucia Ocean Beach walk](https://youtu.be/vSJC8ixIYBk) 30K (says "DLSS 5", so check it's the real game)
  - [GameValue – Deep diving in the ocean (4K60)](https://youtu.be/5wK-Lw1zLLw) 14K
  - [GTA 6 Legacy – Lucia enjoying the beach 4K](https://youtu.be/LwnJ5l-sLxQ) 13K
  - [akohonn – Lucia bikini gameplay](https://youtu.be/sHTLOJH81tM) (18 min)
  - [GTA Insider – Lucia bikini gameplay, free roam](https://youtu.be/8T4qoJ5Jrf8)
  - [BustedBro – Lucia's first swim… will a shark eat her?](https://youtu.be/b-w9cSoHyL8) (a funny hook)
  - [Hippo Reddy – Lucia in the pool vs Lucia & Jason jumping in](https://youtu.be/5Xt6Xmw8D9I)
  - [MEHTIOU – Jason & Lucia beach walk](https://youtu.be/67OHWje0-tY)
- **Where to get swimwear (guide angle):**
  - [Dragonsubmann – Basic swimsuit location](https://youtu.be/XP1Ephr1LTk)
  - [Grand Theft Guides – Jason's swim shorts & stores](https://youtu.be/nrmnfjv4qhg)
  - [AlphaZin – Where to buy Lucia a bikini](https://youtu.be/BfdPqwjJxnw) 23K
  - [LaazrGaming – All swimwear items](https://youtu.be/Qaiu1AjDKD8) 23K
  - [EPICTREASURE – Bikini store at Ocean Beach](https://youtu.be/aAkWF-yVktw) 177K
  - Dragonsubmann's Ocean Beach store-tour series
- **What we learned:** supply is thin. Most pure swimsuit free-roam videos have under 15K views; the big ones are the romance and beach-date scenes. Best model: swimwear plus a funny situation ("Lucia's first swim… will a shark eat her?"), not just her body.
- **Leave out:**
  - "leaked gameplay" Shorts (Play Beat Gaming, LaazrGaming leak): not real or outdated
  - GTA 5 videos
  - "shower scene" and body-focused Shorts ("Girls at the Beach 😍", "Lucia in Bikini 👀"), which mean less reach and break our "style not body" rule
  - HR-ZN "RTX 5090" (likely a PC mod)

**If we do it:** frame it as fashion/glitch content ("hidden outfit glitch", swimwear stores, beach looks), back views only, no body-focused captions. Probably YouTube first, and Instagram only after the account limit lifts.

## 🔧 For later: a picture-based scene finder (user: "later", 9 Dec)

Today the moment finder only listens (loudness, chat, Whisper text), so it never picks scenic moments. The plan:
1. **Grab frames** with ffmpeg: every 2 s, or only on scene changes.
2. **Make contact sheets** of 16 frames with timestamps, so one Claude call (`ranker.ask(images=...)`) checks 16 moments.
3. **Tag each frame:** the place (beach, sunset, night, city, pool), what's happening (NPC fight, chaos, outfit, scenery), whether a HUD, facecam or text is on screen, and for Lucia whether it's a front or back view and needs a censor bar.
4. **Join matching frames** into segments that fit a recipe (e.g. "beach sunset, no HUD, 15–30 s") and cut them.
5. **Optional:** a local CLIP model ranks frames by a text search for free, so Claude only checks the best.

It builds on `layout.find_webcam` and `stills.py`, which already show frames to Claude. Cost: about 110 Claude calls per hour of video at one frame every 2 s.

## Ideas still to come
The user is sending ideas one at a time. Add each new one as a new "Idea" section above.
