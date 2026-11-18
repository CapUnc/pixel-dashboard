# To do

Open work only. Finished work is in `docs/changelog.md`. This file is kept by the `todo` skill: requests land in the Inbox, triage turns them into numbered items, and "do N" builds one. Numbers never change and are never reused.

Next number: 106 · Last docs audit: 2026-11-18, through item 97

## Waiting on you

Built and ready for you to check, or stuck on your decision. Say "N looks good" to clear a line.

- **Add your garbage reminder (to do 94):** trash night is gone, so add it on the Messages tab, Reminders: "Garbage pickup tomorrow", the 🗑️, starting this Sunday, weekly on Sunday, never ends. Then check it on the board on Sunday, and in This week (if that's switched on).
- **Look at the 3-day calendar during a game (to do 75):** checked 2026-11-18 after the Wolves and Wild finals: each game stays in its day with W (and the score) where the time was. Not seen yet: NOW on a game that's on, since the calendar didn't come up during the replay.
- **Try Live games on the Teams tab during a game (to do 64):** pick a team from a game that is on, wait for the restart, and check its live slide comes into the rotation and drops off after the final. I only checked the list, not an actual follow.

## Questions answered

Read these, then say "done with N".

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

## Inbox

Raw requests, not sorted yet. Run triage to turn them into items.

## Build list

Built top to bottom. Groups have names, so "do <group>" works as well as "do N".

### Quick fixes

Small and quick. Model: Sonnet.

#### 93. Fantasy basketball TONIGHT: highest projection first
- **Effort** 1/5 · **Risk** low · **Model** Sonnet
- **Ask:** on the TONIGHT slide before tip-off (the list of both sides' starters with a game today and their projections), list the players from highest projection to lowest. Today they come in roster order: all of Matt's, then all of his opponent's.
- **Where:** `hoops_matchup` in `pixel/slides.py`: before anyone has played it draws `both` as it comes; once games start it already sorts by points. Each row's projection is `r['proj']` (`fetch_hoops` in `pixel/fantasy.py`).
- **Done when:** a `check.py` assert on `HOOPS_SAMPLE` with every game before tip-off gives the rows in falling projection; Matt sees it on a game night.
- **Depends on:** nothing. (Item 62 may redesign this slide later; this is a one-line sort either way.)
- **Matt's answer (2026-11-18):** a player ruled OUT shows OUT, not ranked by his projection: he goes after everyone who's playing.

#### 100. Console: the Big beat or miss slider moves to the Teams tab
- **Effort** 1/5 · **Risk** low · **Model** Sonnet or Haiku
- **Ask:** move the "Fantasy basketball" card with the "Big beat or miss" slider (setting `big_beat`) from the Settings tab to the Teams tab, in the Fantasy section next to the league cards. Hide it when no fantasy basketball league has been added.
- **Where:** `console/index.html`: the `<section>` holding `#big_beat` (in Settings) moves into the Fantasy fold, after `<div id="leagues">`. `renderLeagues(f)` shows or hides it: a basketball league is one whose `sport` is `'nba'` (football is `'nfl'`). The slider's wiring (`big_beat` in the lists that read and save settings) stays as it is.
- **Done when:** on the Teams tab, Fantasy, the slider shows under the leagues and still saves; with only football leagues (or none) it's hidden; Settings no longer has it.
- **Depends on:** nothing.

### Clean-up

Taking out two features that were never used. Both are mostly deleting code in the same files (the household part and the Messages tab), so they go together. Model: Sonnet.

#### 98. Remove the grocery list
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** take the grocery list out of the app, then add it to `## Long-term ideas` as a future idea, so it isn't lost (what it did: an iPhone Shortcut sent the Reminders list "Grocery List" to the console, and a GROCERY LIST slide showed it).
- **Where:**
  - the slide: `grocery` in `pixel/slides.py` (and its `SLIDES` line), `grocery: 'Grocery list'` in the console's `NAMES`;
  - the endpoint: `/api/grocery` in `pixel/web.py`, and `SHORTCUT_TOKEN` (used only there) in `.env.example`, `compose.yaml`, `docs/nas-setup.md` (its Shortcut line and `.env` line) and `CLAUDE.md`'s Secrets line;
  - the data: `'grocery'` in `Store.DEFAULTS` and the module docstring (`pixel/household.py`), `'grocery'` in `Engine.state` (`pixel/engine.py`);
  - the console: the "Grocery list" card and `#groceryStatus` (`console/index.html`, Messages tab);
  - `check.py` line ~189 (the sample store's `grocery=`), and `CLAUDE.md`'s household and `data/` lines.
- **Done when:** `grep -ri grocer` finds nothing outside the changelog and the new Long-term ideas line; `check.py` prints ok; the Messages tab has no grocery card.
- **Depends on:** nothing.
- **Notes:** nothing is lost: Matt's grocery list is empty and `SHORTCUT_TOKEN` isn't set in `.env` (checked 2026-11-18). The old `grocery` key in `household.json` drops out by itself, since `Store` only loads keys in `DEFAULTS`.

#### 99. Remove the iCloud sign-in
- **Effort** 3/5 · **Risk** medium · **Model** Sonnet
- **Ask:** take out everything for signing in to iCloud, including the console's line "iCloud not connected: add ICLOUD_USER and an app-specific ICLOUD_APP_PASSWORD to .env...". Calendar links (subscribed calendars) stay and keep working.
- **Where:**
  - `pixel/household.py`: the "iCloud calendars (CalDAV)" section (`DAV`, `_dav`, `_href`, `icloud_calendars`, `fetch_calendar`), the `'calendar'` feed ("iCloud calendars"), `'calendars'` in `Store.DEFAULTS`, and the docstrings that name iCloud. Keep whatever the subscribed-calendar code still uses (check before deleting: the event parsing may be shared);
  - `pixel/engine.py`: `calendars` and `calendar_configured` in `Engine.state`, and the `calendar_toggle` action;
  - `pixel/slides.py`: `agenda` reads the `'calendar'` and `'subscribed'` feeds; drop `'calendar'` there and in its `SLIDES` line. The 3-day `calendar` slide (`event_calendar`, team games) is something else; leave it alone;
  - `console/index.html`: `#calStatus`'s iCloud wording, `#calList` and the `.cal` switches (Messages tab, Calendars card);
  - `ICLOUD_USER`/`ICLOUD_APP_PASSWORD` in `.env.example`, `compose.yaml`, `docs/nas-setup.md`; "iCloud" in `CLAUDE.md` (the Secrets line, the household feed line) and the `agenda` docstring;
  - `check.py`: the sample `'calendar'` feed (~line 195): move its event to `'subscribed'` so the slide test still covers an event.
- **Done when:** `grep -ri "icloud\|caldav\|calendar_configured"` finds nothing outside the changelog; `check.py` prints ok; on the Messages tab the Calendars card shows only the subscribed calendars and + Subscribe; with This week switched on, a subscribed calendar's events still show.
- **Depends on:** nothing.
- **Notes:** iCloud was never connected (`ICLOUD_USER` isn't in `.env`, and the saved calendar switches are empty), so nothing is lost. Risk is medium only because This week reads the same feeds: a missed reference would break that slide.

### Messages tab

Matt's redo of the console's Messages tab: the timer joins it, each form gets its own page, pages get a back arrow, the buttons get icons. Built in this order, best after Clean-up (98 and 99 take the grocery list and the iCloud part of Calendars off this tab). Model: Sonnet.

#### 101. Console: the Timer card moves to the Messages tab
- **Effort** 1/5 · **Risk** low · **Model** Sonnet or Haiku
- **Ask:** move the Timer card from the top of Settings to the Messages tab, next to Countdowns and Reminders. Matt: "It makes sense for it to be near countdown and reminders."
- **Where:** `console/index.html`: the `#timerForm` and `#timerRun` sections (now first under Settings) move into the `data-tab="messages"` block, after Reminders. Their script (`timerReset`, `showTimerLeft`, the `#timerStart` handler) works by id, so it stays as is. `CLAUDE.md`'s timer line says "set on Settings, Timer"; change it.
- **Done when:** the Messages tab shows the Timer card after Reminders and a timer still starts and stops from it; Settings has no Timer card.
- **Depends on:** nothing.

#### 102. Console: the Messages tab as buttons, each opening its own page
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** the Messages tab stops showing every form at once. It shows a button each for New message, Countdowns, Reminders and Timer. Tapping one opens its own page with that card (its list and its form), the way Photos, Stocks and News open from Settings now.
- **Where:** `console/index.html`: the cards in `data-tab="messages"` move into new `data-tab` blocks (for example `#message`, `#countdowns`, `#reminders`, `#timer`), reached by their `#hash` through `route()`. The Messages tab keeps a button (a link to the hash) for each. The Photos, Stocks and Articles pages show the pattern: an eyebrow linking back, an `h1`. Check that each card's script still finds its elements once moved (they're looked up by id, so it should). A running timer could show its time left on the Timer button.
- **Done when:** the Messages tab shows the four buttons and nothing else (Calendars: see the open question); each opens its page, and adding a message, a countdown, a reminder and starting a timer still work from those pages.
- **Depends on:** 101. Best after 98 and 99, which remove the grocery card and shrink the Calendars card.
- **Open questions:** the Calendars card (calendar links, kept after item 99) wasn't mentioned. A fifth button "Calendars" with its own page (recommended), or leave it as a card under the buttons, or move it to Settings?

#### 103. Console: a back arrow on every page opened from another page
- **Effort** 2/5 · **Risk** low · **Model** Sonnet or Haiku
- **Ask:** every page opened from another page gets a back arrow at the top left that returns to where you came from: the new Messages pages (item 102), and Photos ("Manage"), Stocks ("Manage") and Articles ("View Articles") from Settings, Features.
- **Where:** `console/index.html`: those pages' headers, now `<p class="eyebrow"><a href="#settings">Settings</a></p><h1>…</h1>`. An arrow link to the parent tab's hash (`#settings`, `#messages`) is enough, since each page has one parent; it should look like the nav's line icons (inline SVG, at least 44 px to tap).
- **Done when:** each of those pages has the arrow at the top left, and tapping it goes back to Settings or Messages.
- **Depends on:** 102 (for the Messages pages; the Settings pages can be done first).

#### 104. Console: icons for the Messages buttons, made with Gemini
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** give each Messages button (New message, Countdowns, Reminders, Timer, and Calendars if it gets one) an icon that fits it. Matt says to make them with the Gemini connection (the key in `.env`).
- **Where:** a one-off script (not part of the service) that asks a Gemini image model for each icon; the results saved under `console/` and used by the buttons from item 102. `pixel/extras.py` (`gemini_json`) shows how the key is read; that's text only, so the image call is new. The key lists these image models (checked 2026-11-18): `gemini-2.5-flash-image`, `gemini-3.1-flash-image`, `gemini-3-pro-image`. Listing them doesn't prove the key may use them (they may need billing); try one first.
- **Done when:** Matt OKs the icons (show him a sheet of them first: art needs his sign-off), and each button shows its icon, clear at phone size on the dark console.
- **Depends on:** 102.
- **Notes:** `CLAUDE.md` says Gemini can't draw usable 16×16 icons. That was for the LED board's tiny pixel icons; these are phone-screen icons at about 24–40 px, where Gemini should do better. If they come out muddy, line icons drawn by hand in SVG (like the nav bar's) are the fallback; ask Matt.

### Timer

A fix to the timer built in item 92. Model: Opus.

#### 105. Timer: redo the ALL DONE! animation
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** on the board, ALL DONE! (a bell swinging, confetti falling, the words flashing white and yellow) looks like it's "moving in slow motion and looks pretty bad". Matt wants it redone.
- **Where:** `_done()` and `done_frames()` in `pixel/timer.py`: 10 frames at 100 ms (`MS`), a 1-second loop, played for the minute after the timer ends (the `timer_done` intro in `timer_slide`, `pixel/slides.py`).
- **Done when:** Matt OKs a plan (what each beat shows, the frame count) and contact sheets, then sees it on the board (the art rule in `CLAUDE.md`). `tools/sheet.py` is for alert samples; the timer's frames can be sheeted with `exports/mockup-code/timer.py` instead.
- **Depends on:** nothing.
- **Notes:** likely causes, not yet proven:
  - The bell swings twice a second over only 10 frames, so each swing is 2 or 3 pictures: it jerks rather than swings.
  - The confetti doesn't line up at the loop's end, so it jumps back every second.
  - The Pixoo plays frames down to 40 ms (`docs/device-notes.md`), so more, faster frames and a longer loop (2 to 4 s) are possible.
  - `docs/device-notes.md` also says a looping GIF where only a small patch changes made the whole board flicker (the book clock's candle). The sand timer's falling stream is that kind of loop: ask Matt whether he saw a flicker in the last 5 minutes.

### Fantasy basketball

The board's matchup total can't be trusted. Worth doing before more of the season goes by. Model: Opus.

#### 62. Fantasy basketball: the total is wrong; redesign so it's useful
- **Effort** 5/5 · **Risk** high · **Model** Opus
- **Ask:** on Friday night the matchup slide showed Matt's total much lower than his real one. Find out why. Then redesign the fantasy basketball slides so the numbers are ones he can trust and use.
- **Where:** `hoops_versus` (the matchup slide, "SO FAR") shows `my_pts` straight from Sleeper's matchup `points` (`fetch_hoops` in `pixel/fantasy.py`). Also `hoops_matchup` (TONIGHT), HOT and LOCK? in `pixel/slides.py`.
- **Done when:** first, a written cause backed by that night's data; then a plan and mock-ups Matt OKs; then the build.
- **Depends on:** nothing. The TONIGHT colours (question 58) can be folded in.
- **Status (2026-11-18):** cause found but not yet proven live. Waiting on the live test below. **No redesign decision until it's in (Matt's call).**
- **Next steps:**
  1. Morning of Thu 11-19 ("check 62"): read week 5's Sleeper matchup for roster 10 and compare Walter and Thomas with their Wednesday box scores (method below).
  2. Fri 11-20: the same for Dosunmu after his Thursday game.
  3. Tell Matt the result, then he picks a direction (options below). Then the plan and mock-ups for his sign-off, then the build.
- **Live test, week 5** (set up with Matt, 2026-11-18). Sleeper at 3 pm Wed 11-18, total 252.3:
  - Ja'Kobe Walter (TOR): locked at 32.2 from Tuesday; plays Wed 11-18, 6:30 pm CT. **The test:** if Sleeper shows his Wednesday game instead of 32.2, the cause is proven. If it stays 32.2, Sleeper follows locks live and Friday's low number has another cause.
  - Meleek Thomas (CLE): not locked, 26.7 from Monday; plays Wed 11-18, 6 pm CT. **The control:** his number should switch to Wednesday's game either way.
  - Ayo Dosunmu (MIN): locked at 41.3 from Tuesday; plays Thu 11-19 vs the Knicks (Matt thought Wednesday). A second test.
  - The games don't need watching live: mid-week the next morning is enough, as long as the new game's score isn't the same as the locked one.
- **Method:** league `1411492642612600832`, Matt is roster 10. Sleeper `matchups/<week>` gives `starters` and `starters_points`. Each game's points come from ESPN box scores scored with the league's `scoring_settings` (`nba_today` and `hoops_points` in `pixel/fantasy.py`). Weeks run Monday to Sunday (week 4 = Nov 9 to 15, week 5 = Nov 16 to 22).
- **Findings so far** (checked 2026-11-18):
  - The board shows Sleeper's `points` as is. The old "leave out tonight's points" rule is gone.
  - The log holds no Sleeper numbers, so Friday's exact figure can't be read back.
  - Sleeper's *final* week-4 numbers do follow his locks: Flagg counts 74.0 from Monday (he played 3 more games), Wembanyama 83.7 from Monday, VanVleet 38.4 and Thomas 25.3 from Tuesday, SGA 52.3 from Thursday. Final total 451.1.
  - **Likely cause:** mid-week, Sleeper's public numbers show each starter's latest game, and only apply his locks when the week settles. On Friday night that would have shown Wembanyama 45.4 (not 83.7), VanVleet 26.9 (not 38.4), and Flagg and Thomas at whatever their Friday games had reached (not 74.0 and 25.3). That's about 90 to 120 points low. It fits the 2026-10-28 check too (424.3 shown, 411.1 real).
  - The opponent's number has the same problem, so UP/DOWN can't be trusted mid-week either.
  - Lineup moves count at once: Collier and Watson count 0 in week 4 despite 3 games each, and Wolf counted 0 this week until he was moved in (his 6.9 showed by 3 pm on 11-18).
- **Options discussed with Matt (no pick yet):**
  - **A. Tap to lock in the console.** The board works out his real total from box scores (locked games, plus the latest game for the rest). It's right for his side, but quietly wrong if he forgets a tap. It still can't know the opponent's locks.
  - **B. Show only what he can act on.** No totals mid-week. Show tonight's players against their projections, each starter's best game so far, games left, and LOCK? when a game beats his best. The total comes back once the week is final. LOCK? may nag about a player he's already locked.
  - **C. Sleeper's private app service**, using his login token. It could get both teams' locks, but: the token is his whole account (lineups, drops, chat, any money on Sleeper), it sits in `.env`, the service can change without notice, it's likely against Sleeper's terms, tokens expire, and it isn't confirmed to report locks. Not recommended; only if nothing else gives a total he can trust.
  - **D. Keep the number, labelled "SLEEPER".** The smallest change, but not useful.
  - **Recommended:** prove the cause first, then B, plus A's tap only to quiet LOCK? for players he's already locked.
- **Stale comment, fix in the build:** the console Locks panel was removed on 2026-10-28, but the comment at the top of the basketball part of `pixel/fantasy.py` still says locks are marked in the console. (`CLAUDE.md` was fixed 2026-11-18.)

### Spotify

Mock-ups first, so Matt can see what's worth showing. Model: Opus.

#### 95. More from Spotify: what else to show
- **Effort** 4/5 · **Risk** medium · **Model** Opus
- **Ask:** show more from Matt's Spotify on the board than what's playing now. He doesn't know yet which data he wants, so start with mock-ups of the choices (top artists or songs, recently played, the board's own listening log, the ideas below); he picks from those. His account only; his wife's is item 96.
- **Where:** `pixel/spotify.py` (sign-in and the feed; `SCOPES` asks for only `user-read-currently-playing user-read-playback-state` today), the `spotify` slide `now_playing` in `pixel/slides.py`, the console's Spotify row in Settings, Features (Connect / Reconnect).
- **Done when:** Matt picks from the mock-ups; a test call proves Spotify still serves that data to his app; it's built and he sees it on the board.
- **Depends on:** nothing.
- **Open questions:** mock-ups first (Matt asked, 2026-11-18; not needed yet). Which data, and how it looks, comes from those.
- **Notes:** a new permission means signing in once more (the console's Spotify Reconnect). What question 72 found:
  - **What it can see now:** only what's playing and the player's state: two permissions, `user-read-currently-playing` and `user-read-playback-state` (`pixel/spotify.py`).
  - **With more permissions** (signing in once more): top artists and top songs for about the last 4 weeks, 6 months or all time (ranked, no play counts); recently played (the last 50 songs, each with its time); saved songs and playlists.
  - **Not available:** play counts, minutes listened, Wrapped. Since late 2024 Spotify has also closed recommendations, related artists and song audio features (tempo, energy) to new apps.
  - **Play counts anyway:** the board already checks what's playing every few seconds, so it could keep its own listening log: most played this week, listening streaks, "a year ago today you were playing...".
  - **His wife's plays (the later task):** on a Family plan each person has their own account, and Spotify only shows whoever signed in. She doesn't need her own developer app: she signs in to Matt's app once, and the board keeps both sign-ins. Since February 2026 an app in Development Mode needs its owner to have Premium (Matt does) and allows at most 5 users, each added by email on Spotify's developer dashboard first.
  - **Caveat:** the 2026 changes took several data calls away from Development Mode apps. Top songs and recently played weren't on the lists found, but Spotify's own guide couldn't be opened, so the first step of building any of this is a test call.
  - **Ideas:** his top artist this month with the artist's picture; "on repeat" from the board's own log; one song each, his and his wife's top song this week; Now playing saying whose account is playing.
  - Sources: [TechCrunch on the 2026 changes](https://techcrunch.com/2026/02/06/spotify-changes-developer-mode-api-to-require-premium-accounts-limits-test-users/), [Spotify's February 2026 migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide), [Spotify scopes](https://developer.spotify.com/documentation/web-api/concepts/scopes), [Get user's top items](https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks).

### Parked

Planned, but Matt said to wait (clock faces: 2026-11-18; his wife's Spotify, after 95). Model: Opus.

#### 19. Clock faces: new faces and redos of the disc golf and book clocks
- **Effort** 5/5 · **Risk** low · **Model** Opus
- **Ask:** one task for all the clock face art work (Matt merged 19, 60, 61 and 76 on 2026-11-18, and parked them). Do each part from a contact sheet Matt signs off first:
    1. **Disc golf clock (was 60):** redraw the basket so it looks like a real disc golf basket, give the backdrop more character (ideas: a tree line, a fairway, a tee sign, clouds), and make two looks, day and dusk (darker, orange-pink horizon, the first stars), with dusk used after sunset. Where: `disc_scene` and `disc_clock` in `pixel/slides.py`; sunset from `sun_times` in `pixel/feeds.py`; the frames are cached by `disc_frames(hm, ampm)`, so the cache key needs the look too. Keep a before-and-after sheet.
    2. **Book clock (was 61):** another pass: remove the candle, make the book look more realistic (page thickness on both sides, a curved spine, a shadow under the book, stepped page edges, a ribbon bookmark), and improve the whole picture. Where: `book_scene`, `book_page`, `book_frames` and `book_clock` in `pixel/slides.py`. CH. and the hour are on the left page, PG. and the minutes on the right; the page turns when the slide comes up and each minute. The docstring ("by candlelight") changes too.
    3. **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    4. **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    5. **Minneapolis skyline clock (was 76):** a new face inspired by a pixel painting Matt saw on Reddit: a night city seen from a hill, a deep blue sky fading to lavender, a teal band on the horizon, the city as thousands of tiny lit dots with streets as lines of dots, dark green dotted trees along the bottom, and one small light-blue jet. His version: the Minneapolis skyline, a day look and a night look chosen by sunrise and sunset (`sun_times` in `pixel/feeds.py`), and a plane flying across, maybe behind the digits (question 77 covers what's possible). Name it `clock_skyline`. **Waits for Matt's skyline reference image and his go-ahead; he said no mock-ups before then.**
       What's possible (from question 77, answered 2026-11-18; Matt: "Noted"):
       - **Style:** the painting is single dots of light, which is what LEDs are, so it suits the board.
       - **Skyline:** about 15 to 25 pixels tall along the bottom fits under big digits. The tall towers (IDS Center, Capella Tower, Wells Fargo Center) can be told apart by their roof shapes. The reference image decides which buildings, seen from which side.
       - **Day and night** from `sun_times`, no new data. Night: a dark blue sky fading to purple, lit windows as single dots, maybe a few twinkling. Day: a light sky and the buildings in colour. A short dusk look around sunset could come later. Quiet hours blank the board from 1 AM to 8 AM, so the night look shows mostly in the evening.
       - **The plane:** about 10 pixels long and 3 tall: a clear jet shape with a line of lit windows.
       - **Where it flies:** over the digits would hide part of the time for a second. Better: **behind the digits** (digits drawn on top with a dark edge; the recommended one), or **its own lane** above the skyline.
       - **How it moves:** either once each time the slide comes up (an intro, like the disc golf throw), or always flying as one looping animation remade each minute as the time changes (the flip clock already remakes itself each minute).
    6. **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
- **Where:** `pixel/slides.py`: a function per new face, registered in `SLIDES` beside `'clock_disc'` and `'clock_flip'`, with an intro if it moves (`ctx.intro`, via `_intro`; the skyline plane uses it too). Name each new slide `clock_<name>`; `SPREAD` in `pixel/engine.py` is a name pattern, so that alone spaces it out like the other clocks.
- **Done when:** each part has Matt's sign-off on its contact sheet (see `CLAUDE.md`), is built, and he has seen it on the board (disc golf by day and after sunset).
- **Depends on:** part 5 needs Matt's skyline reference image.
- **Notes:** big for one session; it can be built a part at a time ("do 19 part 2"), keeping this one item.

#### 96. Spotify: his wife's listening too
- **Effort** 3/5 · **Risk** high · **Model** Opus
- **Ask:** add Matt's wife's Spotify data to what item 95 shows (for example one song each: his and hers this week; Now playing saying whose account is playing). Mock-ups first. Matt expects this to come after 95, as its own task.
- **Where:** `pixel/spotify.py` keeps one sign-in today (the refresh token in `data/spotify.json`); this needs a second one, and the console needs a way for her to sign in.
- **Done when:** she's added as a user on Matt's Spotify developer dashboard, signs in once from the console, Matt OKs the mock-ups, and both show on the board.
- **Depends on:** 95.
- **Open questions:** mock-ups first. Rated high risk because it holds a second person's account.
- **Notes:** on a Family plan each person has their own account and Spotify only shows whoever signed in. She signs in to Matt's app; no developer app of her own. A Development Mode app needs its owner on Premium (Matt is) and takes at most 5 users, each added by email on the developer dashboard first.

## Long-term ideas

Not planned. Kept so they aren't forgotten. Moved here from the old `docs/future-ideas.md`; these were left out to get a working display first.

- **Career milestones** (all sports): e.g. a player's 10,000th career point. ESPN's live game feed has no career totals, so this needs a second data source. Scrapped for now (Oct 27, 2026).
- **Team-stat top-5 flags**: the team page flags players in their league's top 5; flagging the team itself (top 5 in points per game, etc.) needs standings-wide stats for every team.
- **MLS top-5 flags**: ESPN has no MLS leader list.
- **Boost**: the spec's 2-hour extra screen time for one team or league.
- **AI-drawn message pictures**: messages take an emoji since to do 67 (2026-11-18); a picture drawn to order would be the next step.
- **Make the app usable by anyone** (Matt, 2026-11-18, a future idea, possibly a big change): build it as if anyone could use it, with nothing personal to Matt hard-coded. It must behave exactly as it does now for him, but he could hand someone the code and they would set it up for themselves from the console settings: for example the Spotify sign-in, the weather location (a zip code), teams, fantasy leagues, calendars, the Pixoo's address and the like. The one exception is Claude access, since he is still developing it with Claude. **Must not make him set anything up again:** his current settings are migrated automatically, so nothing changes for him. First step when it is planned: list everything personal that is hard-coded or only in `.env` (for example the weather point, `games.TEAMS`, the Sleeper leagues, the Pixoo's IP, the Mac's name in the console address) and decide which belong in settings. Needs a plan and his sign-off before it is built; effort and risk are both high.
- **The NAS move** (Matt, 2026-11-18, moved here from Waiting on you): build the Docker image once, either with Docker Desktop on the Mac or on the NAS, so the display can run there. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys). The photos folder is mounted writable, so uploads work there too. Until then the Mac runs it.
- **Plex** (was question 71; Matt moved it here 2026-11-18): show what's playing on his Plex server, and dim the board while something plays. Possible with nothing extra to pay for.
  - **Data:** the server's local API, asked every 5 seconds (`/status/sessions` with his Plex token): title, show, season and episode, year, poster, length, position (`viewOffset`; time left is length minus position), playing or paused. Webhooks would push each play and pause at once but need Plex Pass.
  - **Dimming:** the board already sends a brightness with every picture (the `brightness` setting), so "dim while playing, back to normal on pause" is small.
  - **What it could show:** the poster (tall: about 40×60 beside the info, or cropped to fill); the title, S2 E5, a progress bar and "1:12 LEFT"; PAUSED at full brightness when paused.
  - **Other ideas:** hold alerts (or keep only big ones) during a movie; "Recently added" with posters; "Up next"; who's watching what, if others stream from his server.
  - **Needs:** his Plex token and the server's address, with the board's computer on the same network. Rough size: effort 4, risk low.
  - Sources: [Plex webhooks](https://support.plex.tv/articles/115002267687-webhooks/), [Plex forum: current playing media and its position](https://forums.plex.tv/t/return-the-current-playing-media-and-its-position/135039), [Plexopedia: listen for events](https://www.plexopedia.com/plex-media-server/api/server/listen-events/).
- **The last play after a football score** (question 83, option 2, moved here 2026-11-18 when to do 82 was checked): after a score, a turnover or a break, the live football slide's bottom half is empty because ESPN sends no down. It could show the last play there, e.g. "TD 12 YD PASS" (ESPN sends it with the game data). Needs a mock-up first.
