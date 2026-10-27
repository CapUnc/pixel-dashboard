# Spec changes

Decisions Matt made after the spec was written. These override the spec.

| Date | Area | Change |
| --- | --- | --- |
| 2026-10-26 | Forecast slide | 3 days (day, high, low, rain/snow chance) instead of 7 days plus a 12-hour chart. Uses the 16×16 weather icons; the 7×7 small forecast icons (asset #34) are no longer needed. |
| 2026-10-26 | Weather now slide | No clock on this slide. |
| 2026-10-26 | Large text | Bigger text gets more detail, not just bigger blocks. Large digits are hand-drawn at 10, 15 and 20 pixels tall (`pixel/font.py`, `BIG`) instead of scaling the 3×5 font. Letters, and sizes without a hand-drawn set, still scale the 3×5 font. |
| 2026-10-26 | Rotation | Slides stay up longer: 30 seconds by default, adjustable from 30 to 120 (spec said 12, from 6 to 30). |
| 2026-10-26 | Layout | A dark 2-pixel border around the whole display. Slides draw on a 60×50 inner canvas (`slides.place`). Only the red stale-data frame and its "!" badge may use the border. |
| 2026-10-26 | Logos | Use team logos wherever they fit, for every sport, instead of the spec's 7–12 px: live slides put them in the top corners (14 px football, 20 px basketball, 16 px default) with the clock between, and a new game preview slide shows 24 px logos with records, start time and TV on game day before kickoff. Logos come from ESPN's dark-background versions, shrunk automatically (`pixel/logos.py`); hand-cleaned files in `assets/logos/` win. Letters show until a logo is available. |
| 2026-10-26 | Win chance | Shown dimmed, not hidden, while ESPN's play data lags the score; hidden only when its period or clock is off. Drawn as one row: percent, bar, percent. |
| 2026-10-26 | Ticker | Games separated by a vertical bar, each ending with its status (Q3, HALF, OT, FINAL). |
| 2026-10-26 | Ticker | Shown only on live game slides and live fantasy matchups. Every other slide uses the full screen (60×60 inside the border). |
| 2026-10-26 | Final | When ESPN marks a game Final, the live slide is replaced right away by the final summary. The final summary (logos, score with the winner bright, each team's top performer: points or passing yards) takes the game's live slot for 15 minutes, then stays in the normal rotation for 4 hours. |
| 2026-10-26 | Long text | Text too wide for its space scrolls side to side inside that space instead of being cut off (`slides.marquee`). The fantasy matchup shows full team names this way; lists (standings, league matchups) keep 6-letter short names. On the Pixoo, scrolling areas use its built-in scrolling text, like the ticker. |
| 2026-10-26 | NDSU | NDSU moved to the FBS (Mountain West) in 2026, so its games are looked up on the FBS scoreboard first, then FCS. The FCS championship is still followed per the spec (open question for Matt). |
| 2026-10-26 | Digests | Team pages show record, standings (division place, then conference and league rank), results and upcoming games with TV. Live-tier teams get a dashboard; digest teams a digest every other rotation. Top-5 stat flags are not built yet. |
| 2026-10-26 | Wild | Moved from Digest to Live by default. |
| 2026-10-26 | Final summary | Logos 26 px (up from 18); FINAL moves under the score beside the stat name; stat leaders take turns through up to three categories (PTS, REB, AST; PASS, RUSH, REC YDS; goals, assists, points). |
| 2026-10-26 | Return TDs | Kick and punt return touchdowns use style C: close-up runner with speed lines and a yards-to-go counter, then TOUCHDOWN with fireworks. Sprites come from the Gemini asset factory (returner close-up #11, firework burst #29); speed lines, counter and text are drawn by code. |
| 2026-10-27 | Off-season | A team's info (dashboard, digest, calendar) hides once its own season is over: no game in the last or next 10 days, even while its league plays on (the Twins during the World Series). |
| 2026-10-27 | Team pages | Short names (WOLVES); standings as division place and league place ('1ST CENTRAL', '3RD IN NHL'); only the next game, with TV on the line under it. Nothing scrolls. |
| 2026-10-27 | Fantasy | Automatic short names that fit without scrolling (longest word that fits; editable in Teams). Standings and league matchups scroll down a row a second under a pinned 'league name / STANDINGS' header; no week label, no PF/PA row. When the win chance reaches 100% either way, the live matchup becomes a WON/LOST result screen. |
| 2026-10-27 | Calendar | The next 3 days as columns with 16 px logos (12 px when two games share a day). |
| 2026-10-27 | Weather | Rain, snow and wind are animated in code behind the current-weather slide. |
| 2026-10-27 | Asset factory | Several options per asset, each shown in a mock scene at real size; Matt picks one. Gemini gets a black canvas to draw on. Near-black outlines become LEDs off. |
| 2026-10-27 | Logos | Logos are shrunk with the smooth "average" method (style C: smooth resize, every LED its true averaged color). When a logo has a thin one-color outer stroke (Vikings white, Packers gold), its outer ring of LEDs is drawn solid in that color so the edge has no dim gaps (docs/logo-outline-fix.png). Crisp "majority" and team-color "silhouette" styles were compared (docs/logo-options-fixed.png, docs/logo-silhouettes.png) and not chosen. |
| 2026-10-27 | Fantasy basketball | Today's points per player come from ESPN box scores scored with the league's own settings (they match Sleeper exactly); Sleeper's per-game projections give today's projection and games left this week. Locks are marked in the console (Teams tab) and clear each week. The lock suggestion is its own blinking slide. Base athlete art is parked for now (rounds in docs/base_*-chunky.png and docs/base_*-tecmo.png). |
| 2026-10-27 | Top-5 flags | Players in their league's top 5 of a stat (ESPN's leader lists; FCS for NDSU) take turns with the two standings lines on the team page, 5 seconds each, since the page has no room to scroll. Team-stat top 5 and MLS players are not covered: ESPN has no list for them. |
| 2026-10-27 | Championships | Each followed college football team automatically adds its conference title game and its division's national title game (FBS: the College Football Playoff final; FCS: the FCS title), looked up from ESPN. For NDSU in 2026 that's the Mountain West championship and the CFP final. The FCS title game stays followed too, as Matt asked. |
