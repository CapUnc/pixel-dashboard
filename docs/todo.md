# To do

Open work only. Finished work is in `docs/changelog.md`. This file is kept by the `todo` skill: requests land in the Inbox, triage turns them into numbered items, and "do N" builds one. Numbers never change and are never reused.

Next number: 91 · Last docs audit: none yet

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on you

Built and ready for you to check, or stuck on your decision. Say "N looks good" to clear a line.

- **Look at the Viking eating the cheese (to do 54):** the GIF is `exports/skol/skol.gif`, the contact sheet `exports/skol/sheet.png`. It is built but not on the board until you say so (it needs a restart). Changed from the plan: the wheel drops away at the end and a fresh one comes up, instead of turning to a fresh edge. It stays up for the day after a Vikings win and comes down after a loss.
- **Look at the 3-day calendar during a game (to do 75):** checked 2026-11-18 after the Wolves and Wild finals: each game stays in its day with W (and the score) where the time was. Not seen yet: NOW on a game that's on, since the calendar didn't come up during the replay.
- **Look at the Teams tab (to do 65):** checked 2026-11-18: one section open at a time, remembered after a reload. Only the look is left for you: it was built without a mock-up, so say if it should change.
- **Try Live games on the Teams tab during a game (to do 64):** pick a team from a game that is on, wait for the restart, and check its live slide comes into the rotation and drops off after the final. I only checked the list, not an actual follow.

## Questions answered

Read these, then say "done with N".

#### 57. Should an AI (Haiku) shorten the This week event titles?
**Short answer: not first.** Try simple rules plus a short name you set for repeating events. Add AI only if that isn't enough, and only if you're happy for calendar titles to leave the house.
- **The real problem is room.** After the icon, day and time, a row has about 8 to 10 letters left. `agenda` in `pixel/slides.py` cuts the title to fit (`_fit`).
- **Rules do most of it:** drop filler words ("appointment", "the", "with"), use short forms (DR, APPT, PRAC), and let you give a repeating event a nickname once in the console (Soccer practice → SOCCER).
- **AI would do it well:** ask for a 2-word label for each new title and keep the answer. Titles rarely change, so that's a handful of calls a week and costs next to nothing. If the AI is down, the rules take over.
- **Which AI:** Gemini is already wired in (`gemini_json` in `pixel/extras.py`, with a cheaper fallback model). A Claude model like Haiku would do the job just as well, but it means a second account and key for no gain.
- **A decision for you:** `gemini_json` is written to send out only public text (headlines, history). Calendar titles are private (names, doctors, places). Sending them to Google or Anthropic changes that rule.

#### 58. TONIGHT slide: how to tell a live player from a finished one
**Today:** each row is a name (teal is yours, coral is theirs) and points. The points are white while his game is on. When it's final they turn green (your player) or red (theirs) (`_hoops_value` in `pixel/slides.py`). So colour is doing three jobs at once, which is why it doesn't read. (Earlier, green and red meant beat or missed projection: changelog 2026-11-02, "Tonight list".)
**Options, simplest first:**
1. **Dim the finished rows.** Live rows at full brightness, finished rows at half, points white. "Bright = still playing" reads from across the room, and dim already means "not live" on these slides (projections are dim). Costs no space. **My pick.**
2. **A live dot:** a small blinking dot before a live player's name. Very clear; costs 2 columns of the name.
3. **Live players first,** then a thin line, then finished ones. Gives the order a meaning but breaks "most points first".
4. **His game clock (Q3 4:12) taking turns with his points.** Busy; not recommended.
- **Data:** each row already knows his game's state (not started, on, final) from ESPN, so any option is easy.
- **Mock-ups:** cheap and worth it. One sheet with 1, 2, and 1 and 2 together. Say which you want and it becomes an item (it fits with item 62).

#### 70. The Vikings and Packers animation
(Rewritten 2026-11-18: the first answer missed this slide, which was built on the Mac while this list was being triaged.)

It's **the Viking eating the cheese**, the `skol_cheese` slide (to do 54, `pixel/skol.py` and `skol_cheese` in `pixel/slides.py`).
- **It's a normal slide in the rotation,** not an alert. It gets a turn like any other slide in the shuffled pass (30 seconds by default). It's only switched on for Vikings–Packers days.
- **When it can show:** the Vikings' game feed has a game today against Green Bay (GB), home or away. Otherwise the slide is skipped. The day is the game's start date in Minnesota time, so in practice it shows from when the screen comes on in the morning.
  - Before kickoff and during the game, it's in the rotation. While the game is live, the game itself takes 80% of the turns, so the Viking comes up less often then.
  - After the final: a Vikings win keeps it up for the rest of the day. A loss or a tie takes it down straight away.
- **How it plays:** while its turn is up, the board plays it as one looping animation: 36 frames in 3.6 seconds, with SKOL held for the last 1.4 seconds, round and round. An alert can still play over it, and the loop starts again afterwards.
- **Only the Vikings' game counts.** A Packers game against another team doesn't bring it up.
- **You can also show it any time** from the console (Settings, Test mode, Show a slide now: `skol_cheese`), but only on a Vikings–Packers day, because on other days the slide has nothing to show.
- **Separately, the football alerts** (touchdowns, field goals, turnovers, the win screen) play over any slide when something happens in the Vikings' or Packers' games. They're drawn as Vikings vs Packers in every sample, which may be why they come to mind too.

#### 71. Plex
**Yes, it's possible, and it works without paying for anything extra.**
- **What Plex gives:** your Plex server has a local web API. Asking it what's playing (`/status/sessions`, with your Plex token) returns:
  - the title, the show, season and episode, and the year;
  - the poster;
  - the length, and how far in you are (`viewOffset`). Time left is length minus position.
  - whether it's playing or paused.
- **How fast:** asking every 5 seconds catches a play or pause within a few seconds. Plex can also push each play, pause, resume and stop the moment it happens (webhooks), but webhooks need Plex Pass on the server owner's account. Asking every 5 seconds is enough.
- **Dimming:** the board already sends a brightness with every picture (the `brightness` setting). "Dim while playing, back to normal on pause" is a small change.
- **What it could show:**
  - the poster: posters are tall, so about 40×60 beside the info, or cropped to fill the screen;
  - the title, S2 E5, a progress bar and "1:12 LEFT";
  - when paused: full brightness, maybe PAUSED over the poster.
- **Other ideas:**
  - Hold alerts, or keep only the big ones, while a movie plays.
  - A "Recently added" slide: new movies and episodes on your server, with posters.
  - "Up next": the next episode of what you're watching.
  - If others stream from your server: who's watching what.
- **What it needs:**
  - your Plex token (copied once from Plex) and the server's address;
  - the board's computer on the same network as the server.
- **Rough size:** effort 4, risk low.
- Sources: [Plex webhooks](https://support.plex.tv/articles/115002267687-webhooks/), [Plex forum: current playing media and its position](https://forums.plex.tv/t/return-the-current-playing-media-and-its-position/135039), [Plexopedia: listen for events](https://www.plexopedia.com/plex-media-server/api/server/listen-events/).

#### 72. Spotify
**What it can see now:** only what's playing and the player's state. It asks for just two permissions (`user-read-currently-playing` and `user-read-playback-state` in `pixel/spotify.py`).

**With more permissions** (you'd sign in once more):
- **Top artists and top songs** for about the last 4 weeks, 6 months, or all time. Spotify ranks them but gives no play counts.
- **Recently played:** your last 50 songs, with the time each was played.
- **Saved songs and your playlists.**

**What isn't there:** play counts, minutes listened, or Wrapped. Since late 2024, Spotify has also closed recommendations, related artists and song "audio features" (tempo, energy) to new apps.

**A way to get play counts anyway:** the board already checks what's playing every few seconds. It could keep its own listening log. After a few weeks it could show your most played songs this week, listening streaks, or "a year ago today you were playing...".

**Your wife's plays:**
- Each person on a Family plan has their own account, and Spotify only shows the data of whoever signed in.
- She doesn't need her own developer app. She signs in to your app once, and the board keeps both sign-ins.
- Since February 2026, an app in Development Mode (yours) needs its owner to have Premium, which you do. It also allows at most 5 users, each added by email in the app's settings on Spotify's developer dashboard. So you'd add her there first.

**A caveat:** those 2026 changes took several data calls away from Development Mode apps. Top songs and recently played weren't on the lists I found, but I couldn't open Spotify's own guide from here. So the first step of building any of this is a test call.

**Ideas:**
- Your top artist this month, with the artist's picture.
- "On repeat", from the board's own log.
- One song each: yours and your wife's top song this week.
- Now playing says whose account is playing.

Sources: [TechCrunch on the 2026 changes](https://techcrunch.com/2026/02/06/spotify-changes-developer-mode-api-to-require-premium-accounts-limits-test-users/), [Spotify's February 2026 migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide), [Spotify scopes](https://developer.spotify.com/documentation/web-api/concepts/scopes), [Get user's top items](https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks).

#### 77. Minneapolis skyline clock: what's possible
**Yes, it's possible, and the style suits the board.** The painting is made of single dots of light, which is exactly what LEDs are.
- **Skyline:** about 15 to 25 pixels tall along the bottom fits under big digits. The tall towers (IDS Center, Capella Tower, Wells Fargo Center) can be told apart by their roof shapes. Your reference image will decide which buildings, seen from which side.
- **Day and night:** the board already works out sunrise and sunset for home (`sun_times` in `pixel/feeds.py`), so picking the look needs no new data.
  - **Night:** a dark blue sky fading to purple, lit windows as single dots, maybe a few twinkling.
  - **Day:** a light sky and the buildings in colour.
  - A short dusk look around sunset could come later.
  - Quiet hours blank the board from 1 AM to 8 AM, so you'll mostly see the night look in the evening.
- **The plane:** at this size a plane is about 10 pixels long and 3 tall. That's enough for a clear jet shape with a line of lit windows.
- **In front of the digits?** The digits are the biggest thing on the clock, so a plane crossing over them would hide part of the time for a second. Two ways look better:
  - **Behind the digits:** the digits are drawn on top with a dark edge, and the plane slips behind them. It looks layered and the time stays readable. **My pick.**
  - **Its own lane** above the skyline.
- **How it moves:**
  - **Once per showing:** the clock faces play a short animation when they come up, then hold a still picture (`ctx.intro`). A plane crossing once each time the slide comes up works today, like the disc golf throw.
  - **Always flying:** a plane flying the whole time would be one looping animation, the way scrolling text works now. It has to be remade each minute as the time changes, which the flip clock already does.
- **Next:** no mock-ups yet, as you asked. Item 76 starts when you send the skyline reference.

## Inbox

Raw requests, not sorted yet. Run triage to turn them into items.

## Build list

Built top to bottom. Groups have names, so "do <group>" works as well as "do N".

### Quick fixes

Small console and slide fixes from testing, each in one file. Model: Sonnet.

#### 87. Live basketball: a long leader name touches its stat
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** on the live basketball slide, the two leader rows under the scores keep at least one empty column between the player's name and his number (Matt's gap rule). Seen replaying the Wolves game on 2026-11-18: "T.SHANNON JR." touched his "4" (AST) (`exports/check-2026-11-18/replay-nba.png`, first frame).
- **Where:** `live_game` in `pixel/slides.py` (the `basketball` leaders branch: `marquee(img, ctx, (0, y), W - text_width(number) - 3, name, c)`), and `marquee` / `_fit` near the top of the same file, plus how the engine draws scrolling text (`draw_scrolls`).
- **Done when:** a check in `check.py` renders that leader row with a long name and finds an empty column before the number, both as a still and in the scrolling GIF frames.
- **Depends on:** nothing.
- **Notes:** the width passed already leaves 3 columns, so the overlap is probably in how the scroll is clipped or how `_fit` cuts the name. Find out which before changing it.

#### 88. Console: a Manage link for Stocks
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** the Stocks row on Settings, Features gets a "Manage" link beside its switch, styled like Photos' "Manage". It opens everything you'd expect for managing the stocks followed: the S&P 500 and VTI (always shown), your own tickers with their latest price and change, and adding and removing them (up to 4).
- **Where:** `console/index.html`: the Stocks row and the "My stocks" drop-down (`stockBox`, `stockList`, `stockAdd`), the Photos row's `<a href="#photos">Manage</a>` and the `data-tab` pages; `my_stocks` in `pixel/web.py`; the stocks feed in `pixel/extras.py`.
- **Done when:** tapping Manage shows the followed stocks with prices, and adding and removing a ticker works there and reaches the board.
- **Depends on:** nothing.
- **Notes:** the simplest shape is its own page like Photos (`#stocks`), with the drop-down's contents moved into it and the drop-down removed.

#### 89. Console: a View Articles link for News
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** the News row on Settings, Features gets a "View Articles" link beside its switch, styled like Photos' "Manage". It lists the headlines on the board, each a link to its article.
- **Where:** `console/index.html`: the News row and the "Headlines on the board" drop-down (`newsBox`, `newsList`), which already lists them with links (to do 63).
- **Done when:** tapping View Articles shows the headline list, and each link opens its article.
- **Depends on:** nothing.
- **Notes:** the list already exists in the drop-down; this is mostly moving it behind the link.

#### 90. Teams tab: each league's logo
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** on the console's Teams tab, each league's section heading shows that league's logo beside its name.
- **Where:** `console/index.html`, where `#tiers` is drawn (`s.leagues.map(...)`, `<h2>${esc(l.name)}</h2>`); the league list comes from `/api/state` (`leagues`: `football/nfl`, `basketball/nba`, `soccer/usa.1`...).
- **Done when:** every league heading on the Teams tab shows its logo, in light and dark, at phone width.
- **Depends on:** nothing.
- **Matt's pick (2026-11-18):** college football gets a logo too, not just its name.
- **Notes:** ESPN's scoreboard for each league (`site.api.espn.com/apis/site/v2/sports/<league>/scoreboard`) lists the league's logos in `leagues[0].logos`, a default one and a `dark` one (checked 2026-11-18). NFL: `https://a.espncdn.com/i/teamlogos/leagues/500/nfl.png` and `.../500-dark/nfl.png`; the others follow that pattern (MLS is `soccer/usa.1` in our list, logo `mls.png`). College football: `https://a.espncdn.com/redesign/assets/img/icons/NCAASports_Football.png`. Fetching them from the scoreboard, or keeping the seven addresses in a table, both work.

### Fantasy basketball

The board's matchup total can't be trusted. Worth doing before more of the season goes by. Model: Opus.

#### 62. Fantasy basketball: the total is wrong; redesign so it's useful
- **Effort** 5/5 · **Risk** high · **Model** Opus
- **Ask:** on Friday night the matchup slide showed Matt's total much lower than his real one. Find out why. Then redesign the fantasy basketball slides so the numbers are ones he can trust and use.
- **Where:** `hoops_versus` (the matchup slide, "SO FAR") shows `my_pts` straight from Sleeper's matchup `points` (`fetch_hoops` in `pixel/fantasy.py`). Also `hoops_matchup` (TONIGHT), HOT and LOCK? in `pixel/slides.py`.
- **Done when:** first, a written cause backed by that night's data; then a plan and mock-ups Matt OKs; then the build.
- **Depends on:** nothing. The TONIGHT colours (question 58) can be folded in.
- **Notes:**
  - Known cause, from the changelog (2026-10-28, "Locks"): Sleeper's public data ignores Lock-In. It counts each unlocked starter's latest game and says nothing about locks. That day it said 424.3 when his real locked total was 411.1. So the board's total goes wrong whenever his locks differ from his players' latest games, in either direction.
  - An older entry (2026-10-28, "Fantasy basketball, simpler") says totals leave out tonight's points while games are on. Check whether that's still true: it alone would make a Friday-night total low.
  - Stale docs: the console Locks panel was removed then, but `CLAUDE.md` ("Matt marks locks in the console") and a comment at the top of the basketball part of `pixel/fantasy.py` still say locks are marked in the console. Fix both here.
  - Ideas for the redesign:
    - Bring back a simple "I locked him" tap in the console, so the board can work out the real total.
    - Or drop the total and show what he can act on: who's still to play, who's worth locking.
    - Or label it "SLEEPER" so it isn't mistaken for the real number.
  - Data for Friday: `data/logs/pixel.log`, and Sleeper's matchups for that week.



### Slide redesigns (mock-ups first)

Each one needs Matt's pick from mock-ups before it's built. Model: Opus.

#### 79. Forecast slide: use the empty bottom
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** the 3-day forecast fills its screen, instead of leaving the bottom quarter empty on dry days.
- **Where:** `forecast` in `pixel/slides.py`; the weather data from `fetch_weather` and `_days` in `pixel/feeds.py`.
- **Matt's pick (question 78, option 1, 2026-11-18):** always show the chance of rain or snow, as a small bar plus the number, so the bottom row is never empty, even at 0%.
- **Done when:** a mock-up of option 1 is signed off, it's built, and Matt sees it on the board.
- **Depends on:** nothing (the pick is made; the mock-up still needs his yes).

#### 66. Birthday countdowns: mock-ups
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** show Matt mock-ups of how the countdown slide could look for birthdays (3 or 4 looks, for the days before and for the day itself), then build the one he picks. Nothing changes on the board until he picks.
- **Where:** `countdown` in `pixel/slides.py` (today: an icon, the name and the days left; on the day, falling confetti and TODAY!). The text comes from `household.countdown_text`; the cake icon is in `pixel/icons.py`.
- **Done when:** the mock-up sheet is made, Matt picks one, and it's built and seen on the board.
- **Depends on:** nothing.
- **Notes:** countdowns show for the 30 days before. Christmas uses the same slide.

#### 56. Redesign the This week slide
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** redesign the This week slide so it works with what's really on Matt's calendar: today the long event titles don't fit. Make several mock-ups to choose from, then build the one he picks.
- **Where:** `agenda` in `pixel/slides.py`. It shows one row per event (icon, day, time, the title cut to fit with `_fit`) through `list_slide`. Events come from the `calendar` and `subscribed` feeds (`pixel/household.py`), plus trash day and countdowns. The slide has its own switch (Settings, This week; off for now).
- **Done when:** Matt picks a mock-up made from his real events (on the Mac: the console, or `data/household.json`), it's built, and he checks it on the board.
- **Depends on:** Matt's answer to question 57 (how to shorten titles).
- **Open questions:** may calendar titles be sent to an AI (question 57)?
- **Notes:** mock-up ideas:
  - one day per page (TODAY, then each day) with bigger text;
  - a week strip with dots on busy days, and today's events listed under it;
  - nicknames for repeating events.

#### 67. Messages: better pictures, always centred, emoji
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** redo how messages look with a picture.
  - The pictures look good.
  - The picture and the text are centred together, however much text there is.
  - He can add an emoji to a message, and it's drawn as the biggest picture that still fits with the text.
- **Where:** `_message` in `pixel/slides.py`. Today a 7×8 icon is blown up 3 times to 21×24 at the top, with the text under it, starting from the top. The console's message form is in `console/index.html` (`#msgText`, `#msgPic`); messages are stored in `data/household.json` (`pixel/household.py`).
- **Done when:** Matt OKs mock-ups of a short, a medium and a long message with an emoji. It's built, and an emoji typed on his phone shows on the board.
- **Depends on:** nothing.
- **Notes:**
  - The board has no emoji font of its own, so emoji are drawn from an emoji image set and shrunk to LED size. On the Mac, Pillow can use Apple's emoji font (at its one size, then shrunk). In Docker on the NAS that font isn't there, so bundle an open set (Twemoji or Noto; check the licence) in `assets/`.
  - Some emoji turn to mush at 20 pixels. Test the common ones (heart, cake, pizza, party, sun), and keep the hand-drawn icons as a fallback.
  - Related: "AI-drawn message pictures" in Long-term ideas.

### Clock faces (mock-ups first)

Art work: contact sheets and Matt's sign-off before anything goes on the board. Model: Opus.

#### 60. Disc golf clock: a real basket, more character, day and dusk
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:**
  - Redraw the basket so it looks more like a real disc golf basket.
  - Give the backdrop more character.
  - Make two looks, day and dusk (darker), with dusk used after sunset.
- **Where:** `disc_scene` and `disc_clock` in `pixel/slides.py`, all drawn in code (a gradient sky, flat green ground, the pole, band, chains and tray). Sunrise and sunset come from `sun_times` in `pixel/feeds.py`. The frames are cached by `disc_frames(hm, ampm)`; the cache key needs the look as well.
- **Done when:** Matt OKs contact sheets of the new basket and both looks. It's built, and he sees it on the board by day and after sunset.
- **Depends on:** nothing.
- **Notes:**
  - Backdrop ideas: a tree line, a fairway, a tee sign, clouds. Dusk: an orange-pink horizon and the first stars.
  - Keep a before-and-after sheet for Matt. The archive rule in `CLAUDE.md` is for alerts, but a comparison helps.

#### 61. Book clock: no candle, a more realistic book
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** another pass at the book clock. Remove the candle, make the book look more realistic, and improve the whole picture.
- **Where:** `book_scene`, `book_page`, `book_frames` and `book_clock` in `pixel/slides.py`. CH. and the hour are on the left page, PG. and the minutes on the right. The page turns when the slide comes up and each minute.
- **Done when:** Matt OKs contact sheets; it's built and seen on the board.
- **Depends on:** nothing.
- **Notes:** ideas for realism: page thickness on both sides, a curved spine, a shadow under the book, stepped page edges, a ribbon bookmark. The docstring ("by candlelight") changes too.

### Parked

Planned, but Matt said to wait (2026-11-03: the disc golf and flip clocks first, now built). Model: Opus.

#### 19. More clock faces
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** three more clock faces for the rotation, each from a mock-up Matt already picked:
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
- **Where:** `pixel/slides.py`: a function per face, registered in `SLIDES` beside `'clock_disc'` and `'clock_flip'`. An intro if it moves (`ctx.intro`, via `_intro`).
- **Notes:** name each slide `clock_<name>`. `SPREAD` in `pixel/engine.py` is a name pattern, so that alone spaces it out like the other clocks.
- **Done when:** each face shows in the rotation, spaced like the other clocks, and Matt has signed off its contact sheet (art needs his sign-off first, see `CLAUDE.md`).
- **Depends on:** nothing.

#### 76. Minneapolis skyline clock face
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** a new clock face inspired by a pixel painting Matt saw on Reddit. The painting: a night city seen from a hill, a deep blue sky fading to lavender, a teal band on the horizon, the city as thousands of tiny lit dots with the streets as lines of dots, dark green dotted trees along the bottom, and one small light-blue jet. His version:
  - the Minneapolis skyline;
  - a day look and a night look, chosen by sunrise and sunset;
  - a plane flying across, maybe in front of the digits.
- **Where:** a new slide named `clock_skyline` in `pixel/slides.py` (named `clock_...` so `SPREAD` spaces it like the other clocks); `sun_times` in `pixel/feeds.py`; `_intro` for the plane.
- **Done when:** Matt OKs mock-ups; it's built and seen on the board.
- **Depends on:** Matt's skyline reference image and his go-ahead. **He said to wait for him before any mock-ups.**
- **Notes:** question 77 covers what's possible: sizes, the plane behind the digits, and how it can move.

## Long-term ideas

Not planned. Kept so they aren't forgotten. Moved here from the old `docs/future-ideas.md`; these were left out to get a working display first.

- **Career milestones** (all sports): e.g. a player's 10,000th career point. ESPN's live game feed has no career totals, so this needs a second data source. Scrapped for now (Oct 27, 2026).
- **Team-stat top-5 flags**: the team page flags players in their league's top 5; flagging the team itself (top 5 in points per game, etc.) needs standings-wide stats for every team.
- **MLS top-5 flags**: ESPN has no MLS leader list.
- **Boost**: the spec's 2-hour extra screen time for one team or league.
- **AI-drawn message pictures**: messages take none, an icon, or an approved asset for now.
- **Make the app usable by anyone** (Matt, 2026-11-18, a future idea, possibly a big change): build it as if anyone could use it, with nothing personal to Matt hard-coded. It must behave exactly as it does now for him, but he could hand someone the code and they would set it up for themselves from the console settings: for example the Spotify sign-in, the weather location (a zip code), teams, fantasy leagues, calendars, the Pixoo's address and the like. The one exception is Claude access, since he is still developing it with Claude. **Must not make him set anything up again:** his current settings are migrated automatically, so nothing changes for him. First step when it is planned: list everything personal that is hard-coded or only in `.env` (for example the weather point, `games.TEAMS`, the Sleeper leagues, the Pixoo's IP, the Mac's name in the console address) and decide which belong in settings. Needs a plan and his sign-off before it is built; effort and risk are both high.
- **The NAS move** (Matt, 2026-11-18, moved here from Waiting on you): build the Docker image once, either with Docker Desktop on the Mac or on the NAS, so the display can run there. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys). The photos folder is mounted writable, so uploads work there too. Until then the Mac runs it.
- **The last play after a football score** (question 83, option 2, moved here 2026-11-18 when to do 82 was checked): after a score, a turnover or a break, the live football slide's bottom half is empty because ESPN sends no down. It could show the last play there, e.g. "TD 12 YD PASS" (ESPN sends it with the game data). Needs a mock-up first.
