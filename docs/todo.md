# To do

Open work only. Finished work is in `docs/changelog.md`. This file is kept by the `todo` skill: requests land in the Inbox, triage turns them into numbered items, and "do N" builds one. Numbers never change and are never reused.

Next number: 55 · Last docs audit: none yet

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on you

Built and ready for you to check, or stuck on your decision. Say "N looks good" to clear a line.

- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **Review on the review page:** Red card (the walk-off, 33), Second yellow (32), and the four shootout kicks (34). A shootout replay can be played from Settings, Test mode: `usa.1 · 2025-10-27-SEA-at-MIN` and `nhl · 2025-11-01-DAL-at-FLA`.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Photos: the + beside Photos in Settings, from your phone (http://Matts-Mac-mini.local:8064).
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.
- **Check the 2026-11-14 fixes on the board:**
  - Anything you switch on or add in the console (a feature, a calendar, a message, a countdown) should go up on the board straight away.
  - Up next on Home should only list slides that really show.
  - Fantasy standings should start at the bottom and scroll up to first place. They show only on days without NFL games, so nobody has seen it on the board yet.
- **Review the football replays again on the review page (to dos 49 to 52):** Rushing TD, Fumble, Receiving TD, Interception and Pick six all changed from your notes. Things to judge: the new shoulder pads in the last close-up, and the pick six's run back.
- **Review Penalty on the review page (to dos 35 and 53):** the new penalty box, and the doorway no longer covers him as he steps in.
- **Review the last two hockey replays on the review page (to do 48):** Hockey goal and Empty-net goal. The other six are approved. Nobody has seen any of them on the board yet.

## Questions answered

Read these, then say "done with N".

## Inbox

Raw requests, not sorted yet. Run triage to turn them into items.
- (2026-11-18) Bug, the upcoming games calendar (`event_calendar` in `pixel/slides.py`: the next 3 days as columns, each game as a logo, start time and opponent; see "Calendar" in `docs/changelog.md`, 2026-10-27): once a game has started or finished it drops off the slide, so a day that did have a game can show as a day with no games. Expected: the game stays in its day's column after it starts and after it ends, and a day that had a game never reads as empty. Check how the games are chosen (probably only games not yet started) and what the column should show for a live or finished game (for example the score or a final marker, or just the same logo and time).
- (2026-11-18) [question] The Vikings and Packers animation: Matt asks exactly how it works. Is it part of the normal slide rotation now, or what decides when it shows? Explain the logic in plain words: what triggers it, how often, what it looks like, and which part of the code does it (start from the Vikings and Packers slides and alerts in `pixel/slides.py`, `pixel/anim.py`, `pixel/football.py` and the rotation rules in `pixel/engine.py`; if it is not clear which animation he means, say what you found and ask). Research only, nothing to build.
- (2026-11-18) [question] Plex: Matt runs a Plex server, which has an API. Could the board use it as a feature? His ideas: while he watches a movie or show on Plex the board dims and shows info about it, maybe the time remaining, maybe the poster art; when he pauses it goes back to full brightness. Is that possible (what Plex's API and its session or webhook data give us, how the board would learn about play and pause quickly, what the Mac mini and Pixoo would need, and the 64×64 limits for poster art)? What other features could be built from Plex? Research only, nothing to build.
- (2026-11-18) [question] Spotify: what other data can the project's current Spotify access see (see `pixel/spotify.py` and the scopes it asks for): play counts, top artists and tracks, recently played, saved music, playlists? Matt and his wife share a family Spotify account. Can the project see her plays too, or does she need to set up her own developer app and sign-in? Tell him the cool things that are possible. Also check that Spotify's current API rules (some endpoints were cut back for new apps) allow each thing before promising it. Research only, nothing to build.
- (2026-11-18) Console (`console/index.html`): the "Test mode" section (around the heading "Test mode") should be hidden inside a collapsed section that opens on a click, because Matt rarely uses it and does not want to see it all the time. Move it below the Alerts section too (the `Alerts` heading in Settings, around line 240).
- (2026-11-18) Console Settings and the Stocks slide (`stocks` in `pixel/slides.py`, `STOCKS` and `fetch_stocks` in `pixel/extras.py`): let Matt follow his own stocks. Keep the two main ones (S&P 500 and VTI) in rotation exactly as they are now. Add a place in Settings next to the Stocks switch to type a ticker symbol. The service checks that it can get price data for that symbol (so it can be shown) before accepting it, and then adds it to the stocks rotation. He should also be able to remove one. Saved in `data/settings.json` like other console settings.
- (2026-11-18) Console photos (`console/index.html`: the Photos row in Settings has a "Crops" link to `#photos`, and the `photos` tab with `loadPhotos()` and `photoList`; data from `pixel/web.py`): the link is called "Crops", but removing a photo is also done there, so it should be called "Manage". Redo the page itself too: show a grid of the photos that are in use, and clicking one opens it to adjust its crop or remove it, instead of the current list.
- (2026-11-18) Console Teams tab (`console/index.html`, the Teams section, with `pixel/web.py` for the data): redesign it to be cleaner. Make two separate sections, Fantasy and Teams, that click open and closed. While closed, each shows how many teams are followed. Temporary follows (teams followed for a week from the console, see `follows` in `docs/changelog.md` and `CLAUDE.md`) get their own count with a different icon, and that count is hidden when there are no temporary teams. Show Matt a mock-up of the new tab before building (his rule: design work needs his sign-off).
- (2026-11-18) Birthday countdowns (`countdown` in `pixel/slides.py`, data from `household.countdown_text`): Matt wants to see a mock-up of what the countdown slide could look like (birthdays specifically, with the cake icon). Several looks to choose from; nothing goes on the board until he picks one.
- (2026-11-18) Messages redesign (`message` in `pixel/slides.py`, messages and their pictures set in the console and stored in `data/household.json`). Matt said explicitly not to build this now. He wants: the pictures to look good; the picture and text always centred, however much text there is; and to be able to type just an emoji and have it turned into the biggest picture that still fits beside the text. Today a message takes no picture, an icon, or an approved asset (see "AI-drawn message pictures" in Long-term ideas). The emoji must be drawn at LED size by code, since the board has no emoji font; check which emoji font or images can be used and that they look right at that size. Needs a plan and mock-ups for his sign-off first.
- (2026-11-18) Bug, console Settings page (`console/index.html`, the Photos row in Settings, the round "+" button with `aria-label="Add photos"`): the plus sign is not centred in its circle. Expected: the + sits exactly in the middle.
- (2026-11-18) Fantasy basketball slides (the `hoops_*` slides in `pixel/slides.py` and the basketball data in `pixel/fantasy.py`; Matt's league uses a "lock" format where he marks locked players in the console, see `CLAUDE.md`: Sleeper has no basketball lock status): on Friday night (2026-11-14 or 2026-11-13; check the log and recordings) the total the board showed for Matt's team was much lower than his real total. Matt guesses the lock format causes many problems. He wants the fantasy basketball display redesigned so the information is actually useful to him. First work out why the number was too low (what is counted, what is skipped, how locks change it), then propose what the screen should show instead, with mock-ups for his sign-off (`CLAUDE.md`: art and layout changes need his sign-off).
- (2026-11-18) News slide (`news` in `pixel/slides.py`, data from `fetch_news` in `pixel/extras.py`): add a link in the console (http://localhost:8064, `console/index.html` and `pixel/web.py`) so Matt can open and read the whole article behind a headline shown on the board. Needs the article URL kept with each headline; check that the news source gives one.
- (2026-11-18) Console (`console/index.html` and `pixel/web.py`): add a "Live games" button. Clicking it lists the games that are live right now and lets Matt choose one to follow, so the board shows that single game. Check how the console already forces a slide (`POST /api/action`, `{"do":"show","slide":...}`) and how a live game's slide is chosen (`LIVE` set and `live_share` in `pixel/engine.py`), and say how "follow one game" should end (back to rotation by itself when the game ends, or by a button).
- (2026-11-18) [question] How does the off-season logic work? Matt's example: the Minnesota United (MNUFC) team page still shows even though they are in the off-season. The MLS season is in its playoffs, but MNUFC did not make the playoffs. Explain how it works now, in plain words: the rules for hiding a team's info are in `CLAUDE.md` and `docs/changelog.md` (2026-10-27 "Off-season": hidden when there is no game in the last or next 10 days) and the code is around `in_season` and `_season_span` in `pixel/games.py`, plus the `in_season` use in `pixel/engine.py`. Then say whether the logic makes sense, in particular for a team that missed the playoffs while its league is still playing, and what it should be. If it needs changing, suggest the change. Matt wants the logic to make sense.
- (2026-11-18) Disc golf clock (`disc_clock` in `pixel/slides.py`, slide `clock_disc`): redo the basket so it looks more realistic, and improve the backdrop so it has more character. Then give it two looks: a daytime one, and a dusk or darker one used after sunset. The slide would pick between them by the time of day (sunset time should come from the weather feed or a sunset calculation; check what exists). Art work: per `CLAUDE.md`, Matt needs a concrete plan and contact sheets or mock-ups for sign-off before it goes on the board, and the replaced version gets archived (`tools/archive.py`).
- (2026-11-18) Book clock (`book_clock` in `pixel/slides.py`, slide `clock_book`): another pass. Remove the candle. Make the book look more realistic, and improve the overall look. Art work: same sign-off and archive rules as above (`CLAUDE.md`).
- (2026-11-18) [question] Fantasy basketball "TONIGHT" slide (`hoops_matchup` and `_hoops_value` in `pixel/slides.py`: both teams' starters in one list, most points first, Matt's in teal and his opponent's in coral). Right now a score turns green (Matt's player) or red (his opponent's) when that player's game is finished (`state == 'post'`), and is white while the game is still on (`state == 'in'`). Matt says this colour coding isn't working for him: he can't tell at a glance whether a player's night is still going or finished. He wants to brainstorm simple ways to show it, and wants it kept simple. Please give several options (for example a small marker for live players, dimming finished players, or a different colour split), say what each costs in the 64×64 space, and what ESPN or Sleeper data tells us about a player being live versus done. Mock-ups of the options go with the answer, since art changes need Matt's sign-off (`CLAUDE.md`).

- (2026-11-18) Redesign the "This week" slide (`agenda` in `pixel/slides.py`: one row per calendar event, trash day and countdown for the next 7 days, built with `list_slide`). Matt says it doesn't work well with what is really on his calendar now: the event titles are long and don't fit the 60 px width. Idea from Matt: shorten each event to a few key words, or a short summary, maybe with a very cheap AI model (he suggested Haiku). He wants the whole presentation redesigned, and wants several mock-ups of different looks to choose from (per `CLAUDE.md`, art and animation work needs his sign-off on mock-ups before anything goes on the board).
- (2026-11-18) [question] For the "This week" slide: is using a small AI model (Haiku) to shorten calendar event titles a good idea compared with simple rules (cut filler words, abbreviations, fit-to-width)? Matt asked "what do you think?" Things to cover: cost, speed, whether it runs on each refresh or once per new event (and is cached), what happens when the API is down, and that the board only has about 10 characters of room per line. The project already uses Gemini (see `.env.example`), so say whether that fits better than adding a Claude key.

- (2026-11-18) Bug, Timberwolves team page (`team_page` in `pixel/slides.py`: record, standings, next game): after today's game ended, the page correctly moved on to the next game, so it knows today's game is over, but the record still shows the record from before today's game. Expected: the record includes today's result as soon as the game is final.

## Build list

Built top to bottom. Groups have names, so "do <group>" works as well as "do N".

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

## Long-term ideas

Not planned. Kept so they aren't forgotten. Moved here from the old `docs/future-ideas.md`; these were left out to get a working display first.

- **Career milestones** (all sports): e.g. a player's 10,000th career point. ESPN's live game feed has no career totals, so this needs a second data source. Scrapped for now (Oct 27, 2026).
- **Team-stat top-5 flags**: the team page flags players in their league's top 5; flagging the team itself (top 5 in points per game, etc.) needs standings-wide stats for every team.
- **MLS top-5 flags**: ESPN has no MLS leader list.
- **Boost**: the spec's 2-hour extra screen time for one team or league.
- **AI-drawn message pictures**: messages take none, an icon, or an approved asset for now.
