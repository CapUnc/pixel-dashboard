# Pixel Dashboard: how it runs, and how to change it

Matt's living-room display: a Divoom Pixoo-64 (64×64 LEDs) fed by a Python service on his Mac. Slides
rotate (clock, weather, sports, fantasy, household, Spotify...), and live games interrupt with animated alerts.
This file is the map. Read it before changing anything, so you don't have to rediscover how things fit together.

## Sources of truth

- **The spec:** `/Users/Sather/Downloads/Pixel Display Spec for Claude Code.md`. `docs/changelog.md` overrides it: every finished change and decision, newest first, newer entries winning. Add an entry whenever behaviour changes.
- **What's open:** `docs/todo.md` holds only open work: Waiting on you, Questions answered, the Inbox, the build list in named groups, and Long-term ideas at the bottom. Finished work is removed from it; the record is `docs/changelog.md` plus git.
- **Device measurements:** `docs/device-notes.md` (what the real Pixoo does, measured and filmed). `docs/alert-design-plan.md` covers the alert design that came out of them.
- **Animation timeline:** `archive/README.md` lists every replaced alert animation, newest first, each with before and after GIFs. Nothing there is loaded. When you replace an alert's animation, add an entry: run `tools/archive.py <date>-<what> before "Sample name"` ahead of the change and again with `after` once it is built, then add the folder's README and a row in the timeline.
- Other docs: `docs/nas-setup.md` (the pending Docker/NAS move), `docs/first-checks.md`, `docs/review-fixes-plan.md` (history).

## How changes are made here

This project uses the `todo` skill (`.claude/skills/todo/`). Its steps are the rules; the short version:

- **Nothing is changed on the spot.** New requests, bugs, ideas and questions go in the Inbox in `docs/todo.md`. Triage turns them into numbered items.
  - Exception: Matt says "now".
  - Exception: it's a bug in work this session is still building.
- **"do N" or "do <group>" builds from `docs/todo.md`:** plan, build, check, update the docs, add a changelog entry, remove the item, then one commit that names the number.
- **`docs/todo.md` holds only open work.** `docs/changelog.md` records what was finished and why. Item numbers never change and are never reused.

## How Matt works (follow these)

- **Animation and art work needs a concrete plan and his sign-off first:** what each beat shows, the frame count, and contact sheets before anything goes on the board. New or changed alerts go on the review page (below) before they count as done.
- **Commits:** small, with plain-English messages that name the to-do number ("... (to do 17)"), and the `Co-Authored-By` line the session asks for.
- **Writing style for docs and messages:** plain words, short sentences, no jargon. Matt reads these.

## Running it

- **It runs as a launchd agent**, `local.pixel-dashboard` (`deploy/pixel.plist`): `uv run python -m pixel` in this folder, kept alive by launchd.
  - Restart: `launchctl kickstart -k gui/$(id -u)/local.pixel-dashboard`.
  - **Never** start a second copy with `nohup uv run python -m pixel`. A shell-started process borrows the launching app's Local Network permission, and loses the Pixoo ("No route to host") when that app quits.
- **Code changes reach the board only after a restart.**
- **Log:** `data/logs/pixel.log`. There are always "Connection pool is full" warnings at start-up; they're harmless.
- **Console:** http://localhost:8064 (`console/index.html` plus `pixel/web.py`).
  - Shows the live view, settings and messages, and can play any alert sample or show any slide.
  - Tabs: Home, Teams, Messages, Settings. Pages opened from Settings, Features: Photos (Manage), Stocks (Manage), News (View Articles). Messages is five buttons (New message, Countdowns, Reminders, Timer, Calendars), each opening its own page. Their icons are Gemini-drawn (`tools/gemini_icons.py`) and embedded as masks in the page's CSS (`.ic-<name>`). Each page is a `data-tab` reached by its `#hash` (`#newmessage`, `#countdowns`, `#reminders`, `#timer`, `#calendars`). Pages opened from another page have a back arrow (`.back`) to it.
  - On Matt's phone: http://192.168.0.64:8064, or http://Matts-Mac-mini.local:8064 if the address changes.
  - JSON API: `POST /api/action` with `{"do":"show","slide":"clock_flip"}` forces a slide; `{"do":"rotate"}` hands back to the rotation.
- **Simulator:** without `PIXOO_IP` set, a Tk window stands in for the Pixoo (use uv's managed Python, which has Tk). It shows stills only, not GIF intros.
- **Self-check:** `uv run python check.py` prints `ok`. Run it before every commit. Add an assert for any new logic (it's one long file of asserts, grouped by feature).
- **Secrets:** `.env` (see `.env.example`): `PIXOO_IP`, Gemini, Spotify, and `NWS_CONTACT` (sent to the weather service with each request).
- **The Pixoo:** at 192.168.0.56. Check it's alive with `curl -s -X POST http://192.168.0.56/post -d '{"Command":"Channel/GetIndex"}'`.
- **When the board freezes,** read the "pixoo push failed" lines in the log:
  - Connection reset or timeouts, and curl fails too: the Pixoo itself is hung. Unplug it and plug it back in.
  - "No route to host", but curl works: the service lost LAN access. Restart the service.

## The main loop

`pixel/__main__.py` starts every feed thread and the console, then loops every 0.25 s (0.05 s while an alert plays):

1. **`Engine.tick()`** (`pixel/engine.py`):
   - Builds a render context.
   - Asks the `Scheduler` for this slot's slide.
   - Collects new alerts from the game feeds (`take_alerts`).
   - Starts or continues an alert over the dimmed slide (`play_alert`).
   - Returns the 64×64 view.
2. **Alert animations:** if `engine.animation` is set, `Output.play()` sends the whole alert to the Pixoo as one GIF.
3. **`Output.show(view, ..., motion, intro)`** (`Output` in `engine.py`) sends the picture. Every picture goes as a GIF the Pixoo fetches from the console (`pixel/gif.py`), not as a raw upload. In order:
   - a slide intro GIF, if its key is new;
   - a looping GIF for scrolling text;
   - otherwise the still, when it has changed.

**Feeds** (`pixel/feeds.py` `Feed`): each runs in its own thread, retries with backoff and keeps its last good `data`. A slide whose feed is stale gets a warning frame. The feeds are:
- weather (NWS);
- games and team info (`pixel/games.py`, ESPN);
- Sleeper fantasy (`pixel/fantasy.py`);
- household (`pixel/household.py`: NWS alerts, radar, subscribed calendars, messages, countdowns, reminders);
- extras (`pixel/extras.py`: photos, stocks, news, MN history);
- Spotify (`pixel/spotify.py`).
- **Football's missing down:** `keep_down` (`pixel/games.py`) carries the last down over for up to 4 minutes (`down_stale`, drawn dim) unless the score, the ball or the drive changed.
- **After a final** the game's `info_<key>` feed (record, results, schedule) is refreshed at once and again 10 minutes later (`Engine.refresh_info_after_finals`, `info_refresh_due`), not left for its 3-hour poll.

**Quiet hours** (settings `quiet_on`/`quiet_off`) blank the screen. A running timer, severe weather and a live "live-tier" game keep it on.

## Slides

**The slide contract** (`pixel/slides.py`):
- `fn(ctx)` returns a 60×60 image (`new()`), or `None` when its data isn't there; a `None` slide is skipped.
- `place()` puts the image 2 px in from the edge, so the 2 px border stays dark. Never draw on it.
- Register the slide in `SLIDES` as `'name': (fn, ('feed names',))`.
- Game slides are generated per team at the bottom of the file, and the `LIVE` set marks the ones that take live-game turns. The 3-day `calendar` slide (`event_calendar`) shows followed teams' games as columns.
- **Lists** (standings, fantasy, the basketball TONIGHT list) use `list_slide`: a pinned title over rows that scroll a whole row at a time. Rows taller than the usual 6 pass `step` (TONIGHT's rows are 8, for the game bar under each name).
- **A feature with its own switch** (This week, photos, stocks, news, Spotify, MN history, Christmas): the slide checks `_on(ctx, '<setting>')`; add the setting to `DEFAULTS` and to `Engine.FEATURE_SLIDES` (`engine.py`), so switching it on shows the slide at once, and a row in Settings, Features with `data-setting`.

**What `ctx` has:**
- `now` (Chicago time), `feeds`, `settings`;
- `elapsed`: seconds into this slide;
- `cycle` and `slot`: the rotation counters;
- `scrolls`: text too wide to fit. Draw it with `marquee(img, ctx, xy, width, text, color)`, which adds it to `ctx.scrolls`; the engine then sends it as a looping GIF.
- `intro`: a slide sets `ctx.intro = (key, frames, ms a frame)` to play its frames once as a GIF when the key is new, then its still. A fourth item, `True`, makes it loop while the slide is up (`skol_cheese`, the Vikings–Packers day slide in `pixel/skol.py`). Use `_intro(ctx, key, frames)`, which adds the slot to the key so the intro plays once per showing. The clock faces use this: `disc_clock`, and `flip_clock`, whose key includes the minute so it flips each minute. Cache the frames (`lru_cache`), because `render` runs every tick.

**Text:** `pixel/font.py`.
- `draw_text`, `draw_centered`, `draw_right`, `text_width`, `fit_scale`.
- Scale 1 is the 3×5 font (capitals only). Scales 2–4 use hand-drawn digits or the Jersey pixel fonts (`assets/fonts`), at 10, 15 or 20 px tall.
- The Pixoo's own fonts are too big, so all text is drawn into the frames.
- **Leave a gap (Matt's rule, 2026-11-09):** always at least one empty row or column between text and the edge of any tile, band, box or border. The only exception is inside animations.

**Emoji** (`pixel/emoji.py`): messages and countdowns can carry one emoji.
- `picture(emoji, size)` draws it from Apple's emoji font and shrinks it to LED size; `centre_x()` centres it by the middle of its colour, not its box (Matt's pick). `split(text)` takes emoji out of typed text.
- Only on the Mac: elsewhere (the NAS) `picture()` returns None until an open emoji set is bundled. Joined emoji (skin tones, families) draw only their first part, and flags don't draw: Pillow here has no text shaping.
- The console's previews come from `GET /api/preview?kind=...` (`slides.preview`), which draws the real slide from the form.

**Countdowns** (`pixel/countdowns.py`, the `countdown` slide): one look for every type. A calendar page from 30 days to 2; at 1 day the page hops (a looping GIF); on the day a cake (birthday), linked rings (anniversary) or fireworks with TODAY! and the countdown's emoji (Other). `frames()` returns one still or `N` looping frames; the slide hands loops to the board with `ctx.intro = (..., True)`.
- **Christmas** is its own slide (`christmas`, switch `christmas` in Settings, Features), drawn in the same file: from 25 days out the scene fills in (`xmas_stage`), and on the day it loops and takes the day from the `holiday` slide. The console's preview can force any day for one turn (`{"do":"show","slide":"christmas","days":N}`).

**The timer** (to do 92, `pixel/timer.py`, the `timer` slide): set on Messages, Timer page (actions `timer_start` with `minutes` or `until`, and `stay`; `timer_stop`). One at a time, whole minutes, under 3 hours, held only in `Engine.timer`, so a restart clears it.
- Until the last 5 minutes it shows TIMER and the time left; then a sand timer (after Matt's picture) that runs out with it.
- "Stay on screen" takes the screen like New Year's Eve (`timer.takes_screen` in `Engine.tick`); "Take turns" is a slide in the rotation. Either way the last 30 seconds and a minute of ALL DONE! take the screen.
- ALL DONE! (`done_frames`) is a 3-second loop of 50 ms frames (`DONE_MS`), so the bell swings smoothly; every motion fits the loop a whole number of times, so it doesn't jump back.
- The timer wins over alerts: none starts from 50 seconds before the takeover (`timer.holds_alerts`; they wait in the queue), and one still playing (a win screen runs a minute) is cut off (`Engine.cut`, `Output.cut`).
- It goes to the board as one looping GIF for each 5 seconds (`timer.loop`), not one a second: fewer pushes, fewer Pixoo drop-outs. A drop-out still costs 30 seconds.

**Reminders** (to do 94, the `reminder` slide; they replaced the old trash night): Matt's repeating reminders, set up on the Messages tab's Reminders page and kept in `household.json`. Each shows all day on its days in the message look (`message_card`), and in green on This week. The repeat rules copy Apple's (`household.reminder_on`): every N weeks on some weekdays (weeks start on Sunday), or every N months on dates or the n-th weekday, with an optional end date. `clean_reminder` checks the console's form; the actions are `reminder_save` (an edit when it has an id) and `reminder_delete`.

**The rotation** (`Scheduler` in `engine.py`):
- Each pass is shuffled.
- `together()` keeps related slides back to back (weather and forecast, a fantasy league's slides).
- `SPREAD` spaces messages and clock faces through each pass, so two never come up back to back.
- `COOLDOWN` pushes slides shown in the last 4 to the end of the next pass.
- A photo drops in every 3–6 slides.
- While a game is live, it takes `live_share` (80% by default) of the slots. In a break (`game['break']`), its `_break` summary gets one slot (`Scheduler.breaks_seen`), then the game gives its share back to the rotation until play resumes.
- Each slide stays up for `seconds_per_slide` (30 by default).

## Alerts

**The pipeline:**
1. **Detection:** `GameFeed.parse()` (`pixel/games.py`) polls ESPN and records every poll, then `alerts.detect(prev, game, raw, state)` (`pixel/alerts.py`) turns the new plays since the last poll into alert dicts. Alerts are built by `_alert(kind, game, team, label, sub, **extra)`.
2. **Filtering:** `Engine.take_alerts` keeps Minnesota games' alerts (`mn`) and plays with Matt's fantasy starters (`fantasy_tag`). The rest are dropped, and anything over 180 s old is stale and dropped too.
3. **Playing:** `play_alert` calls `anim.steps(alert, slide)` (`pixel/anim.py`) and plays the alert over the slide.
   - Redesigned kinds go through `recipe()`: the action at its own pace, an 800 ms beat, then the card (`alert_card`, flashing for 4 s). Kinds in `CARD_AFTER` play their action with no old text ending (`_end`), then the card. `LABELS` maps a kind to its card label.
   - Older kinds play their `frames_for` timeline at 75 ms a frame, with the last frame held 2 s.
4. **Handing back:** `Output.play` sends the alert as one GIF, and the engine hands back at `hand_back` by sending the slide.

**Adding or changing an alert:**
1. Detection in `alerts.py`. For basketball, see the `detect()` branch, `milestones()` and `dunk()`.
2. A sample in `alerts.SAMPLES`, which the console and the review page use.
3. A branch in `anim.frames_for`, plus `CARD_AFTER`/`LABELS` if it ends on the card.
4. A test in `check.py` that replays a recording (below).
5. Contact sheets, then the review page.

**Recordings:** `data/recordings/<league>/<date>-<away>-at-<home>.jsonl.gz` (git-ignored) holds every poll of every followed game. Replay one in tests through `G.GameFeed(...).parse(poll['raw'])` (see the NFL and NBA tests in `check.py`). This is how detection is checked against real ESPN data.

**ESPN quirks that bit us:**
- Plays get relabelled minutes later (a layup becomes a dunk), so dunks are re-checked every poll.
- Sleeper has no basketball lock status, but its points do follow Matt's locks mid-week (checked live 2026-11-18). An unlocked starter's points switch to his new game the moment it tips off. The console's Locks panel was removed on 2026-10-28.
- ESPN has no win probability for the NHL or MLS.

## Drawing animations

**Building blocks** in `anim.py`:
- `seg(fn, n)`: `n` frames of `fn(img, t)`, with `t` running 0..1.
- `beat()`: holds a moment.
- `ease()`.
- `colors(alert)`: the team colour pair, split when the two teams look alike.
- `art(d, x, y, rows, jersey, flip=)`: hand-drawn letter-map sprites. `O` is the outline, `J` the jersey; the palette is in `art()`.

**Matt's Gemini-drawn players** are in `assets/approved/<sport>/...`:
- `team_sprite` recolours them: magenta becomes the team colour, cyan the trim; black is see-through.
- `closeup_sprite` cleans them up and doubles them for the basketball close-ups (dunker, rebounder, passer, shooter).
- Align poses by a body landmark (the jersey centre, the headband), not by sprite corners. The drawings are cropped differently, so corner alignment makes the body jump.

**Basketball's wide shots** (the dunk, the rebound, the assist):
- Each alert cuts like a TV replay: a wide shot, Matt's close-up for the big moment, then wide again.
- `bk_arena()` draws the side-on court and basket. The small players are the `BK_*` letter maps, drawn with `bk_stand()`; `bk_kit()` gives each one the look of the close-up he cuts to.
- `cut(draw, n, holds)` builds a shot. A picture held twice is slow motion (the timeline is still 75 ms a frame).

**Hockey's replays** (the goal, the penalty shot, shootout attempts):
- `hk_open_net()` is the empty net's close-up: the puck slides in along the ice.
- `hk_closeup()` gives the close-up, straight on at Matt's goalie at twice size; `hk_scores()` is the puck going in; `hk_after()` is the net straight on and wide afterwards (the horn, or the save).
- The goalie is sized to the net: his mask reaches the crossbar. Keep that if either moves.
- A goal's flash is `red_wash()` (the goal light), not a white frame.
- A shootout attempt plays the penalty shot's first 40 frames, so the result has to be on screen inside them.

**Football's replays** (`pixel/football.py`: rushing and receiving touchdowns, the fumble, the interception):
- `run_replay(alert, fumble)` and `pass_replay(alert, picked)`. Each pair must stay the same pictures up to its reveal (the BOOM, or the flash at the catch); `check.py` holds them to it. Change the shared part in one place only.
- The small players are letter maps (`spr()`); the big close-up players are `figure()`, built from joint angles, so a new pose is a line of numbers, not a new drawing.
- `hero()` is the winner's close-up at the end: `'one'`, `'both'` or `'point'`.
- A passing touchdown plays the receiving touchdown's replay; the card names the player.
- The pick six is `pass_replay(alert, picked=True, six=True)`: the interception, then the run back. Kick and fumble returns are still `td_return` in `anim.py`.

**Basketball close-ups:**
- The ball is `closeup_ball()`, cut from the passer's lob drawing, so a flying ball matches the one in a player's hands. Rotate it only in quarter turns; other angles scramble its pixels.
- The rim is `assets/approved/basketball/dunk/rim*.png` (75% size, Matt's pick), drawn at `RIM_AT`, with `hoop_layers()` splitting off the front layer the ball passes behind.
- Gemini can't draw usable 16×16 icons. Draw small art by hand in the `art()` style. Icons are in `pixel/icons.py`.

**Tools** (run from the repo root):
- `uv run python tools/sheet.py "<sample name>" out.png [first] [last]` makes a contact sheet of an alert's frames. Look at it before anything goes to Matt.
- `uv run python tools/review.py <dir> "<sample name>=what changed" ...` updates the review page; the steps are next.

## The review page

Matt approves every alert at https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY ("Pixoo alert review").
1. Read the page with the Artifact tool (`read`), and save its HTML as `<dir>/index.html` in your scratchpad.
2. Run `tools/review.py <dir> "Name=note"` for each changed alert. It renders the alert's GIF and a poster, and adds or replaces its tile in the `ITEMS` list.
3. Publish `<dir>/index.html` to the same url, passing only the new `gifs/<slug>.gif` and `posters/<slug>.png` in `files`. The other published files are kept.
4. Matt's verdicts are in the page's database collection `reviews`: doc id = the slug, with `{approved, notes, rev}`. Read them with ArtifactData. An approval counts only while `rev` matches the GIF's hash, so a re-rendered alert goes back to "To review" by itself. Turn his notes into to-do items.

## Real-Pixoo facts (from `docs/device-notes.md`)

- **GIFs fetched from the console:**
  - They start in about 0.2 s, with no loading screen.
  - Each frame keeps its own duration, up to about 1 s (`gif.MAX_FRAME_MS`; longer holds repeat the frame).
  - They always loop, which is why an alert's or intro's last frame is held about a second past the hand-back.
  - A still sent on top always takes over at once.
  - 240-frame GIFs work.
- **Uploading frames** (the old way, `Output.upload`) is slow and unstable past 16 frames. Don't go back to it.
- **The picture-id counter:** the Pixoo shows a picture only if its id is newer than the last. `_sync_id` lines the counter up once a minute.
- **The HOT flash:** sending everything as GIFs keeps the Pixoo in GIF mode, so its "HOT" flash only shows at start-up.

## Data and deploy

- **`data/`** (git-ignored): `settings.json` (console settings, `follows`: teams added from the console, appended to `games.TEAMS` at start-up, and `my_stocks`: tickers added from the console, up to 4, fetched after the S&P 500 and VTI), `household.json` (Matt's messages, countdowns, reminders, calendar links), `logs/`, `recordings/`, the photo and Spotify state, and `device_tests.jsonl`.
- **`exports/`** (git-ignored): GIFs, mock-ups and sheets for Matt to look at. The scripts that drew mock-ups are in `exports/mockup-code/` (the Shire and clock ones are still needed for parked item 19). Move a batch's mock-ups to the Trash once it's built.
- **`tools/shootout_replay.py`** writes two real shootouts into `data/recordings` as test replays (no live shootout has been recorded yet).
- **The NAS move is pending:** `Dockerfile` and `compose.yaml` are ready (host networking, so the Pixoo can fetch GIFs); `docs/nas-setup.md` has the steps. Until then the Mac runs it.
