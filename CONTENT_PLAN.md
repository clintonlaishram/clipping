# Content plan: 11 Dec 2026 – 5 Jan 2027 (new layouts from 13 Dec)

**Review and approve in the Planner: http://127.0.0.1:8787/planner** (runs with the bot; plays the full-quality final.mp4; Approve / Reject tick the boxes here).

Made 10 Dec. Source numbers (#) are from [`RESOURCES.md`](RESOURCES.md); layouts are in [`layouts/`](layouts/README.md).

## ⚠️ Before day 1

1. ✅ **YouTube reconnected (10 Dec, 00:50)** to Grand Theft Clipper. The login had expired (Google drops it after 7 days while the app is in "Testing"), so nothing posted 5–10 Dec. **Next expiry ≈ 17 Dec** unless you set the Google Cloud OAuth consent screen to "In production". If it expires again: pause posting first, then `python -m gtc youtube-login`.
2. ✅ **Old clips (10 Dec):** the 4 for 11–12 Dec post as they are; the other 26 old renders (old look) were taken off the schedule (status "rejected", kept in the database). From 13 Dec only new clips.
3. ✅ **Old look:** settled: nothing old is used from 13 Dec.
4. ✅ **Streamer finder back on (10 Dec)**, posting only at **03:30 and 23:30** (`schedule.slots`; Indian streamers 23:30) so 07:30 / 13:00 / 17:30 stay free for the new layouts. It fills 13–15 Dec first (`fill_until`), up to 4 clips a day; approve them in Telegram. 42 clips needed in total.
5. **Facebook and Instagram are paused.** Their numbers below count from the day you unpause them.
6. **The bot can't post the new layouts by itself yet.** Until it's wired in, I render each day's 3 videos (and write their scripts) on request.
7. **Instagram risk, once:** these sources are other creators' footage. Our layout, voice and text change it, but it can still count against the limit. Credit the channel in every post.

## Numbers

**11–12 Dec:** the 4 ready streamer clips only. **From 13 Dec nothing made before is used** (user, 10 Dec): every video is made fresh with the new rules. **13 Dec – 5 Jan (24 days):** the full plan.

| | Per day | Total | YouTube | Facebook | Instagram |
|---|---|---|---|---|---|
| New-layout videos (13 Dec – 5 Jan) | 3 | **72** | 72 | 72 | 72 |
| 🌙 Late-night StumpyGTA (Layout 8, censored) | 6 days | **6** | 6 | 6 | 6 |
| Streamer clips (Layout 9) | 2 (1 on the 6 late-night days) | **46** (4 ready for 11–12 Dec + 42 new from the finder) | 46 | 46 | — never |
| **Posts** | | | **124** | **124** | **78** |

**326 posts in total**, from **124 videos** (72 new-layout + 6 late-night to render, 46 streamer clips). Instagram gets 4 posts on the 6 late-night days (user, 10 Dec: OK).

**Videos by layout:**

| Layout | Videos | Slot |
|---|---|---|
| 2 Full-screen aesthetic (incl. the realistic Munoa / DLSS close-ups) | 11 | morning |
| 11 Clean window (silent) | 8 | morning |
| 1 Desk / monitor (wide: crowds, drives) | 5 | morning |
| 4 Fast find | 6 | noon |
| 6 Voice-led story | 6 | noon |
| 3 Guide card | 6 | noon |
| 5 Labelled showcase | 6 | noon |
| 7 Numbered list (series, parts 1–12) | 12 | evening, every other day |
| 10 Chaos, **wide 16:9** (7 at the beach) | 12 | evening, every other day |
| 8 Glitch + censor (🌙 late-night StumpyGTA) | 6 | 23:30 on 6 days |
| **Total to render** | **78** | |

## Daily slots (IST)

| Time (YT · FB) | Instagram | What |
|---|---|---|
| 03:30 | — | Streamer clip (US/UK evening) |
| 07:30 | 08:00 | **Morning · vibes**: Layout 2 / 11 / 1 (music on upload) |
| 13:00 | 13:00 | **Noon · guide / find**: Layout 4 / 6 / 3 / 5 (our narrator) |
| 17:30 | 18:30 | **Evening**: Layout 7 list series (odd days) or Layout 10 chaos (even days) |
| 23:30 | 23:30 (late-night days) | Streamer clip (UK evening / US lunch; Indian streamers go here) · 🌙 on 26, 28, 30 Dec, 1, 3, 5 Jan: the late-night StumpyGTA video on YT · FB · IG |

## Day by day

Tick a box by typing an x inside it: `[ ]` → `[x]`. **Created** = rendered (file ready); **Approved** = you've checked it and it can post. The ready streamer clips are already both.

In titles: `/` = the line break of a 2-line title (Layout 4); `*word*` = the coloured key word (Layout 3).

### Fri 11 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | #57 GamerFleet — Find yourself a girl like Lucia 😭 | | YT · FB | [x] | [x] |
| — | — | New layouts start Sun 13 Dec: today runs on the ready streamer clips | | |  |  |
| 23:30 | 9 Streamer | #74 CoryxKenshin — GTA 6 raccoons wait till you turn around 💀 | | YT · FB | [x] | [x] |

### Sat 12 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | #70 MontanaBlack — This easter egg gives a free bike 👀 | | YT · FB | [x] | [x] |
| — | — | New layouts start Sun 13 Dec: today runs on the ready streamer clips | | |  |  |
| 23:30 | 9 Streamer | #72 CaseOh — This clerk chose violence for minimum wage 💀 | | YT · FB | [x] | [x] |

### Sun 13 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | A hidden cave in GTA 6 👀 | #114 | **case #106** · the hidden cave at the end of the boardwalk (14:36–15:12), 4K, label cropped | [x] | [x] |
| 13:00 · 13:00 | 3 Guide | Where Lucia buys her *beachwear* 👙 | #332 | **case #99** · De'Luge Swimwear, prices from the in-game menus · approved | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 1: 3 free cars most players missed" → ends "part 2 next?" | #1 | **case #108** · with how-to-find text in our own words | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Mon 14 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | GTA 6's beach is PACKED 🤯 | #243 | **case #105** · walk-through of the packed shoreline, 45 s from 19:36 (user), wide · approved | [x] | [x] |
| 13:00 · 13:00 | 5 Showcase | Where Lucia's best pieces come from 👗 | #17 | **case #112** · NOLA try-on: $4,249 snakeskin dress → $1,499 sequin dress, each label pinned to its piece, 1440p | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | She just wanted a tan 😭🌊 | #172 | **case #111** · 🏖️ bikini woman carried past sunbathers into the ocean, 4K (user: woman in swimsuit) | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Tue 15 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | Vice City after dark 🌃 | #139 | **case #114** · night drive over the causeway into the lit skyline (5:45), 1440p; add a trending song on upload | [x] | [x] |
| 13:00 · 13:00 | 4 Fast find | Paul Walker's secret car / is in GTA 6 | #5 | **case #113** · garage break-in → green '95 Eclipse → hotwire, 4K, facecam cropped out | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 2: 3 cars with hidden features" → ends "part 3 next?" | #237 | **case #115** · Windsor (bulletproof) · Zoruzo (spike strips) · Vitello (hidden livery), 3 moments joined, 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Wed 16 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | This spring in GTA 6 looks real 🌴 | #114 | **case #107** · Munoa boardwalk, portrait close-up (user), label cropped | [x] | [x] |
| 13:00 · 13:00 | 6 Story | The luxury watch most players walk past | #14 | **case #117** · the thief-dog watch: Ocean Beach morning → follow the dog → stash (2:28), 4K | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | He messed with the wrong beach Karen 💀 | #164 | **case #116** · 🏖️ bikini woman storms up and argues in his face (0:06), 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Thu 17 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | beach day in Leonida ☀️ | #244 | **case #119** · walk-through → wide (user rule): umbrellas, jet skis, bikini crowd (7:01), 1080p | [x] | [x] |
| 13:00 · 13:00 | 3 Guide | How to unlock *hurricanes* 🌪️ | #286 | **case #118** · storm hook → water tower → bulldozer → bunker → storm, 4K | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 3: 3 calm places in gta 6 to just vibe" → ends "part 4 next?" | #114 · 135 · 130 | **case #120** · Emerald Springs kayak · Port Gellhorn bridge sunset (watermark blurred) · Vice City freeway dusk, 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Fri 18 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | the most beautiful train ride 🚆 | #146 | **case #123** · golden-hour train over the bridges, sunset skyline (10:28), 1440p; add a trending song | [x] | [x] |
| 13:00 · 13:00 | 5 Showcase | Every GTA 6 tattoo and its price 💉 | #25 | **case #122** · Inked Mermaid neck → chest → back, ends on the $8,120 Battle Royale; labels pinned to each tattoo | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | nobody is safe near the water 💀 | #198 | **case #121** · 🏖️ women thrown off the dock into the water (1:15), 1080p (#198, not #200: swimsuit rule) | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Sat 19 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 1 Desk | driving into Vice City at dusk 🌆 | #130 | **case #128** · room A · no-HUD freeway into the pink-sky skyline (1:54), 4K | [x] | [x] |
| 13:00 · 13:00 | 4 Fast find | Free pink Porsche / + a garage | #7 | **case #125** · Auntie's Place → keypad → pink Porsche (Del Rio Blvd Garage, La Perle); subscribe popup removed | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 4: 3 of the rarest cars" → ends "part 5 next?" | #239 | **case #127** · apple-orchard truck · Volatis heli · VCPD Tempesta; burned-in subtitles cropped | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Sun 20 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | Vice Beach in GTA 6 looks THIS real 🏖️ | #132 | **case #131** · walk-through → wide (user rule); no sunset in the source, so midday bikini crowd (0:36), 4K, Lootward logo removed | [x] | [x] |
| 13:00 · 13:00 | 6 Story | The secret cutscene: names in a tree | #29 | **case #129** · heart tree in west Ambrosia → carve → J ♥ L, 4K | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | Jason chose violence at the beach 💀 | #171 | **case #130** · 🏖️ knockdowns down the beach, ends in a brawl (10:29), 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Mon 21 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | watch the rain roll in 🌧️ | #133 | **case #133** · rain curtain over the water, Lucia on the lounger (0:51), 4K; add a trending song | [x] | [x] |
| 13:00 · 13:00 | 3 Guide | The best *clothing stores* in GTA 6 | #16 | **case #134** · Eris + Suburban, 6 moments joined, creator banner/watermark removed, 4K | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 5: 3 easter eggs you walked past" → ends "part 6 next?" | #9 | **case #132** · Michael's boat · Dexter's kill kit · Chiliad eye truck, 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Tue 22 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | under the sea in GTA 6 🐠 | #115 | **case #136** · spotted eagle ray over the diver (21:12), portrait, 4K, @Munoacozy removed | [x] | [x] |
| 13:00 · 13:00 | 5 Showcase | Jason's beach fit: every piece + price 🩳 | #332 | **case #135** · De'Luge shirts + swim shorts, full body, labels pinned (#346 had burned-in text where the crop goes) | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | Lucia caught him at the beach 👀 | #172 | **case #137** · 🏖️ Jason walks into the bikini squad → chaos (0:10), 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Wed 23 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | a quiet beach walk 🐚 | #117 | **case #140** · secluded beach, turquoise surf (35:00), portrait, 4K, @Munoacozy removed | [x] | [x] |
| 13:00 · 13:00 | 4 Fast find | The Spider-Man car / is real | #6 | **case #138** · keypad → garage → red Spiderweb Coquette (Dolphin Dr); subscribe popup cut out | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 6: 3 hidden spots with rewards" → ends "part 7 next?" | #12 | **case #141** · Cool Dog jet ski · bunker APC · UFO alien rescue; subtitles cropped | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Thu 24 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | Christmas Eve night drive 🎄 | #141 | **case #143** · neon boulevard toward the purple tower (3:25), 4K; add a Christmas/trending song | [x] | [x] |
| 13:00 · 13:00 | 6 Story | Christmas gift: a free supercar 🎁 | #3 | **case #144** · 1010 murals → keypad 1010 → Grotti 1010 Cheetah + garage, 4K (#493 dropped: facecam + glitch outfit) | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | who let the bear out on Vice Beach 🐻 | #214 | **case #142** · 🏖️ she opens the Live Animals truck → polar bear chases the beach (2:20), 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Fri 25 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | Merry Christmas from Vice City 🎄 | #131 | **case #147** · walk-through → wide: sunny beach crowd → into the water (27:35), facecam zoomed out | [x] | [x] |
| 13:00 · 13:00 | 3 Guide | How to get the *basic swimsuit* | #345 | **case #145** · Key Lento Kahuna → Basic Swimsuit $54, narration timed to the walk-in | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 7: 3 free gifts in gta 6" → ends "part 8 next?" | #1 | **case #146** · Pixel Elegy · Devil's Rope Gauntlet · Black Widow Amurus (#3/#7 used earlier, #493 dropped) | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Sat 26 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 1 Desk | a taxi ride that looks real 🚕 | #248 | **case #148** · room B · skyline → drone over ramps → waterfront palms (3:12), 1440p | [x] | [x] |
| 13:00 · 13:00 | 5 Showcase | Lucia's luxury try-on: every piece + price 👗 | #17 | **case #150** · Ferruccio Tucci full-body try-on, labels pinned (#328 Tony Montana: only 6 s full body, rest under creator overlays) | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | the elevator was too slow 💀 | #194 | **case #149** · a woman carried to the dusk rooftop and thrown over the rail (0:48), 4K | [x] | [x] |
| 23:30 | 8 Late night (bikini, no mosaic) | 🌙 Jet ski race to the yacht party 🌅 | Zanar (0427QldqFm0) | **case #188** · ramp jump into the sunset, a flip over the bay, arrival at the yacht, Lucia in a red bikini; 4K (StumpyGTA #183 rejected: too pixelated) | [x] | [x] |

### Sun 27 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | boat ride in Vice City ⛵ | #127 | **case #152** · SDR copy, sun glints + chase shot (0:10); no sunset in the source; add a trending song | [x] | [x] |
| 13:00 · 13:00 | 4 Fast find | This dead whale in GTA 6 / hides a loot box | #13 | **case #151** · Gellhorn Raceway beach at sunset → burst whale → cash + glowing rock, 4K | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 8: 3 best outfits for lucia" → ends "part 9 next?" | #17 | **case #153** · Suburban streetwear · Mid city look · Mid beach look (#328 had creator overlays) | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Mon 28 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | Lucia in GTA 6 🎀 | #54 | **case #155** · Lucia on the sand → pink Porsche, portrait, 4K (agent: looks AI/real-life, caption never says official) | [x] | [x] |
| 13:00 · 13:00 | 6 Story | How to get the matching tattoo (secret mission) | #27 | **case #154** · hands hook → Jason tattoos Lucia → matching hands, creator overlays avoided | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | he ran into the water for THEM 💀 | #164 | **case #156** · 🏖️ knockdown → sprint into the surf at two bikini women (4:35), 4K | [x] | [x] |
| 23:30 | 8 Late night (bikini, no mosaic) | 🌙 Speedboat to the yacht party 🛥️ | Skill Games (pROgCE13teo) | **case #189** · speedboat through the downtown canals, Lucia boards the yacht in an orange bikini; 4K (StumpyGTA #184 rejected) | [x] | [x] |

### Tue 29 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | the forest is alive 🌿 | #111 | **case #159** · riverbank → binoculars on wading cranes (5:58), portrait, 4K | [x] | [x] |
| 13:00 · 13:00 | 3 Guide | How to catch *monster fish* 🎣 | #241 | **case #157** · focus glow → cast → fight → Cal's purple challenge → catch, 4K | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 9: 3 things you'd never notice" → ends "part 10 next?" | #10 | **case #158** · choke bet · cop tases partner · boat antennas; presenter inserts cut, 4K | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Wed 30 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | Vice City from above 🚁 | #148 | **case #161** · helicopter along Vice Beach and the coastline (9:53), 4K; add a trending song | [x] | [x] |
| 13:00 · 13:00 | 5 Showcase | Lucia's baddie makeover, every piece 💅 | #22 | **case #163** · pink hair, Alpha Sports tops, plaid skirt → Eris high tops; names only (prices under the creator's facecam) | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | the beach girls had something to say 😭 | #178 | **case #162** · 🏖️ two bikini NPCs get up and argue back (0:12), 4K | [x] | [x] |
| 23:30 | 8 Late night (bikini, no mosaic) | 🌙 Sunset walk on Vice Beach 🌅 | Everything Outdoors (2DD124rAWrY) | **case #190** · Lucia and Jason hand in hand under a pink sky, then storm clouds at the waterline; 720p source (StumpyGTA #182 rejected) | [x] | [x] |

### Thu 31 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | the last sunset of 2026 🌅 | #126 | **case #166** · SDR: sunset through the windshield → bridge under pink clouds, 4K; add a trending song | [x] | [x] |
| 13:00 · 13:00 | 4 Fast find | Loot most players never find / in GTA 6 | #235 | **case #164** · East Lummox caravan → safe → Dead Ringer 1922 x2; letterbox + subtitles cropped, 4K | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 10: 3 places for new year's eve" → ends "part 11 next?" | #336 · 110 | **case #165** · yacht at sunset · rooftop lounge · neon pavilion on the bay (#486 strip club dropped) | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Fri 01 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | first day of 2027 in Vice City ✨ | #104 | **case #168** · walk-through → wide: wading past swimmers, skyline (12:46), SDR 4K | [x] | [x] |
| 13:00 · 13:00 | 6 Story | New year, new car: no key cloner needed 🔑 | #237 | **case #167** · tow-truck trick (1:42), 4K (#496 dropped: live stream with facecam + alerts) | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | new year's fireworks over Vice City 🎆 | #221 | **case #169** · jet past the skyline → dogfight → fireball → WASTED (3:08); the ship never sinks | [x] | [x] |
| 23:30 | 8 Late night (bikini, no mosaic) | 🌙 Yacht party in Vice City 🥂 | Zanar (0427QldqFm0) | **case #191** · Lucia shoots the champagne bottles out of the sky, then the deck party and toast; 4K (StumpyGTA #185 rejected) | [x] | [x] |

### Sat 02 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | Ocean Drive at night 🌴💜 | #109 | **case #172** · Daiquiri Bar crowds → magenta Art Deco strip (1:20:12), 4K | [x] | [x] |
| 13:00 · 13:00 | 3 Guide | Lucia's best *hairstyles* in GTA 6 | #21 | **case #170** · Hair by Clair try-on with prices (#230 had creator text over the faces) | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 11: 3 weather events most players never saw" → ends "part 12 next?" | #278 · 267 · 279 | **case #171** · storm surge flood · hurricane debris · storm-cloud flight | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Sun 03 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 11 Clean | cozy drive in the storm ⛈️ | #144 | **case #174** · rainy neon art-deco strip (9:00), 1440p; add a trending song | [x] | [x] |
| 13:00 · 13:00 | 5 Showcase | Every arm + leg tattoo and its price 💉 | #25 | **case #173** · arms + legs, 8 labels pinned (#23: burned-in creator text) | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | she picked the WRONG metro seat 💀 | #186 | **case #175** · a woman thrown off the moving metro (2:57), 4K | [x] | [x] |
| 23:30 | 8 Late night (bikini, no mosaic) | 🌙 First swim in Vice City 🌊 | GTA Insider (8T4qoJ5Jrf8) | **case #192** · walking into the turquoise sea in a black bikini, 0.8x speed; 1080p (StumpyGTA #186 rejected) | [x] | [x] |

### Mon 04 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | Lucia at the beach 🌴 | #339 | **case #178** · Lucia in the surf → walks toward the camera (2:21), portrait, 4K | [x] | [x] |
| 13:00 · 13:00 | 4 Fast find | The iced-out Patek / location | #15 | **case #177** · Catalan Keys cul-de-sac → roof → back 2nd floor, 1080p | [x] | [x] |
| 17:30 · 18:30 | 7 List | "part 12: 3 secret Fast & Furious cars" → ends "part 13 next?" | #4 | **case #176** · Dom's Chevelle · Charger Daytona · Paul Walker's R34 | [x] | [x] |
| 23:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |

### Tue 05 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder (new rules: bubble or card, 30–40 s, loop) | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 10 Chaos (wide) | walking across Vice City 🎨 | #105 | **case #181** · mural district, sidewalk crowds (2:57:40), SDR 4K | [x] | [x] |
| 13:00 · 13:00 | 6 Story | The secret street-racing cars | #238 | **case #179** · Whistler racetrack: drag cars → Dark Lean → Blue Drake Penumbra, 4K | [x] | [x] |
| 17:30 · 18:30 | 10 Chaos (wide) | wrong place to stand 🐊 | #166 | **case #180** · Jason climbs into the zoo croc pit → croc lunges (#184: only men thrown) | [x] | [x] |
| 23:30 | 8 Late night (bikini, no mosaic) | 🌙 She took the croc out to sea 🐊 | Everything Outdoors (2DD124rAWrY) | **case #193** · grabs a giant inflatable croc by the lifeguard tower and floats out past a boat; 720p (StumpyGTA #187 rejected) | [x] | [x] |

### Wed 06 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | Gave a stranger a ride. Big mistake 💀 | Arean | **case #239** · extra streamer clip (10 Dec fill-up) · YT · FB | [x] | [x] |
| 23:30 | 9 Streamer | Irredeemable? Cops draw guns on sight 💀 | mau | **case #238** · extra streamer clip (10 Dec fill-up) · YT · FB | [x] | [x] |

### Thu 07 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | Recreated a viral TikTok stunt. Wait for it… 😳 | Hazardous | **case #241** · extra streamer clip (10 Dec fill-up) · YT · FB | [x] | [x] |
| 23:30 | 9 Streamer | GTA 6 NPC walks right past a body 💀 | Ando | **case #240** · extra streamer clip (10 Dec fill-up) · YT · FB | [x] | [x] |

### Fri 08 Jan

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | GTA 6 hid a Vice City TV 👀 | The Outlaw | **case #242** · extra streamer clip (10 Dec fill-up) · YT · FB | [x] | [x] |

## Layout 7 series tracker

| Part | Date | Topic | Source |
|---|---|---|---|
| 1 | Sun 13 Dec | 3 free cars most players missed | #1 |
| 2 | Tue 15 Dec | 3 cars with hidden features | #237 |
| 3 | Thu 17 Dec | 3 calm places in gta 6 to just vibe | #114 · 135 · 130 |
| 4 | Sat 19 Dec | 3 of the rarest cars | #239 |
| 5 | Mon 21 Dec | 3 easter eggs you walked past | #9 |
| 6 | Wed 23 Dec | 3 hidden spots with rewards | #12 |
| 7 | Fri 25 Dec | 3 free gifts in gta 6 🎁 | #3 · 7 · 493 |
| 8 | Sun 27 Dec | 3 best outfits for lucia | #328 |
| 9 | Tue 29 Dec | 3 things you'd never notice | #10 |
| 10 | Thu 31 Dec | 3 places for new year's eve | #486 · 336 · 110 |
| 11 | Sat 02 Jan | 3 weather events most players never saw | #278 · 267 · 279 |
| 12 | Mon 04 Jan | 3 secret Fast & Furious cars | #4 |

## 🏖️ Messing with NPCs at the beach (user, 10 Dec: 7 in the roster)

Layout 10 chaos square, game sound kept (the NPC reactions are the joke), music optional in the app. The other 6 chaos slots are non-beach chaos for variety.

| # | Date | Hook | Source |
|---|---|---|---|
| 1 | Mon 14 Dec | Vice Beach has no rules 💀 | #163 |
| 2 | Wed 16 Dec | the Karens of Vice Beach 💀 | #164 |
| 3 | Sun 20 Dec | Jason chose violence at the beach 💀 | #171 |
| 4 | Tue 22 Dec | Lucia caught him at the beach 👀 | #172 |
| 5 | Thu 24 Dec | who let the bear out on Vice Beach 🐻 | #214 |
| 6 | Mon 28 Dec | she's not putting him down 💀 | #202 |
| 7 | Wed 30 Dec | the beach NPCs react to everything 😭 | #178 |

## 🌙 Late-night StumpyGTA (user, 10 Dec)

- **6 videos**, 23:30 IST, on YouTube, Facebook **and Instagram** (Instagram gets 4 posts on those days; user's call).
- **Source:** StumpyGTA's "no panties / naked / nude party" videos. The titles are clickbait: go through the footage, keep the parts that are usable as they are, and the parts that work with the mosaic.
- **Replaced 10 Dec (user: the pixelated videos don't look good):** the six late-night slots now use Lucia-in-a-bikini gameplay, no mosaic (cases #188–#193); the StumpyGTA mosaic videos #182–#187 were rejected. Old notes below kept for reference.
- **Layout 8 with the mosaic over chest and bottom on every frame that needs it** (user, 10 Dec: censored footage from these videos is OK); `check_sheet()` by eye before every post; titles and captions about the situation, never "naked / no panties".
- **Gone through on 10 Dec** (a frame every 20 s, all 20 videos; the 14 age-restricted ones with the user's Safari sign-in). The user's picking order: **bikini / swimsuit first, then back views**, front views with the mosaic last.
- **What's in them:** the titles are clickbait. Lucia's outfit usually has no bottoms, so front and full views need the mosaic over her hips; there's very little true bikini footage, so the 6 picks are the **beach and water** parts: back views on Vice Beach, swimming, jet skis, the resort pool, a sunset beach walk.
- **Not used:** the open 6 (#503, 504, 505, 507, 514's mission, 515: mostly driving and robberies — user: "not useful"), the yacht deck (#506) and pool party (#518): full-nude NPC parties, the gyms (#508 squats, #510): constant close-ups from behind; and #502, #512, #513, #516, #517, #519 (strip clubs, nude parties) were skipped.
- **StumpyGTA clean-up for every clip:** the centred crop removes his facecam (bottom-left); also crop the **social-handle bar** along the bottom edge (~4 %), skip parts with **stream alert pop-ups** (#500), and replace his voice with our narrator.
- **To build:** a tracker that keeps the mosaic on her hips automatically; until then, back-view parts with a few hand-checked boxes.
- ⚠️ Risk (said once): Instagram counts censored nudity as "implied nudity" (less reach, can lengthen the limit or remove the reel); YouTube may age-restrict.

| # | Date | Hook | Video | What we use | Mosaic |
|---|---|---|---|---|---|
| 1 | Sat 26 Dec | Lucia's day at Vice Beach 🏖️ (**case #183** ✅) | #511 | walking the length of Vice Beach among NPCs in bikinis (first ~8 min): mostly back views in a sheer beach cover-up | front views of Lucia + any nude NPC in the background |
| 2 | Mon 28 Dec | Racing the storm back to Vice City ⛈️ (**case #184** ✅) | #506 | swimming, then jet-skiing along the coast and out to the yachts: back views, clean | skip the yacht deck entirely (full-nude party) |
| 3 | Wed 30 Dec | Purple sunset on Vice Beach 🌅 (**case #182** ✅) | #514 | the purple-sunset promenade walk among NPCs: back views | hips on any front / full view |
| 4 | Fri 01 Jan | The beach path through the palms 🌴 (**case #185** ✅; #500 unusable: nudist resort) | #511 | the resort pool: walking past the sun loungers (back views) and swimming | hips on front views, nude sunbathers in the background; skip parts with stream alerts |
| 5 | Sun 03 Jan | Jet ski off Vice Beach 🌊 (**case #186** ✅) | #511 | second half: the jet-ski ride and the beach path through the palms (back views) | front views of Lucia |
| 6 | Tue 05 Jan | Quad bike down Vice Beach 🏝️ (**case #187** ✅) | #508 | the beach run, the ATV on the sand and the sunset gym wide shots only | hips on every shot of her; skip the squat / deadlift close-ups |

## 🎯 Production rules (user, 10 Dec, after the first test videos)

- **Content quality like the saved reels:** a hook in the first second, a payoff before the loop; the strongest moment of each source (`gtc/planned.pick_moment`: Claude scores contact sheets), never a random calm stretch.
- **Framing:** walk-throughs, crowds and messing-with-NPCs videos go **Layout 10 wide** (`aspect: "wide"`, 16:9 across the middle; user, 10 Dec); drives can use the Desk so the people are seen. The realistic "DLSS" footage (Munoa, #54, #337) goes **portrait** (Layout 2) for close-ups.
- **Creator labels / watermarks:** blur or crop them off the source before rendering; also crop game HUD that clashes with the title.
- **Sources in 4K/1440p SDR** where they exist (sharper crops).
- **Files:** `data/renders/<mon>_<dd>/case_<N>/final.mp4` is the upload; the Telegram copy is `telegram/preview_720p.mp4` (720p, never upload it).
- **Approval** in Telegram keeps the planned time from CONTENT_PLAN.md.

## Rules for every video

- 1080p · 30–40 s · seamless loop · no end card · SDR source · our badge only.
- Narrated layouts (3, 4, 5, 6): Claude writes the script from the source guide; facts (names, places, prices) come from the guide, never invented. Game sound at 30 % under the voice.
- Layouts 7 and 11 are silent: add the music in the app. Layout 2 keeps the game quiet (35 %). Layout 10 keeps the game sound.
- No streamer face on screen; replace any streamer voice with our own sound.
- Swimwear and back views are fine; anything topless needs Layout 8's mosaic (not planned here).
- Credit the source channel in the description.
