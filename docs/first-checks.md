# First checks (run Oct 26, 2026)

## Sleeper
- **Leagues from username:** works. `mjsather` → Packers Suck (NFL, 6 playoff teams), Empire League (NFL, 8 playoff teams), Luther basketball 2 (NBA, points). Playoff week start is in league settings.
- **Match Matt's team by roster owner:** works (`rosters[].owner_id == user_id`; also check `co_owners`).
- **Projections endpoint:** works, unauthenticated: `https://api.sleeper.app/projections/{nfl|nba}/{season}/{week}?season_type=regular&position[]=QB...` returns per-player `stats.pts_ppr / pts_half_ppr / pts_std`. NBA projections are per game date.
- **Basketball lock status:** **not exposed** by the public API. No lock field in league, rosters, or matchups. Hint that lock-in is computed elsewhere: Matt's week-1 matchup `points` is 485.2 but roster `fpts` is 562.2. → Use the spec's fallback: Matt marks locks in the console.

## ESPN (unofficial site API)
- **Team colors and logos:** in every scoreboard competitor (`team.color`, `team.alternateColor`, `team.logo`). Some colors are near black (LV `000000`, HOU `021018`) so the auto-brighten rule is needed.
- **Win probability:** NFL yes (169 points for IND @ MIN), NBA yes, WNBA yes, MLB yes, college football yes. **NHL no, MLS no.** The win-chance bar and chart skip those sports.
- **Win probability needs two guards (seen live, MIN @ CLE, Oct 26):** (1) the `winprobability` list is not always in play order (4 of 4 OT games checked had out-of-order steps), so pick the entry for the newest play by `sequenceNumber`, not the last one. (2) Live plays can lag and carry the period's start clock: early in OT every play said 5:00 and the chance pinned at 99.9%, then corrected itself a few minutes later. The display only shows the chance when the newest play's period matches the scoreboard and its clock is within 60 seconds. Finished OT games looked sane.
- **Missed kick reasons:** in play text, e.g. `56 yard field goal is No Good, Wide Left`, `No Good, Wide Right`, `field goal is BLOCKED (G.Stewart)`. Play `type.text` gives `Field Goal Good`, `Field Goal Missed`, `Blocked Field Goal`, `Rushing Touchdown`, `Passing Touchdown`.
- **Red zone flag:** not in finished-game summaries. Plays carry `start.yardsToEndzone`, so red zone = 20 or less. Still to check: the live scoreboard's `situation.isRedZone` during a live game.
- **NDSU (FCS):** the scoreboard needs `groups=81` to include FCS games.
- **MLS:** no play list. Goals come from `keyEvents`.

## Phase 3 findings (Oct 26)
- Finals are flagged in ESPN game notes: "World Series - Game 3", "WNBA Finals - Game 5", plus a series summary. MLS Cup and FCS title wording not seen yet.
- ESPN's scoreboard rejects date ranges; season windows use each league's calendar of game dates instead.
- ESPN standings entries are not in rank order; rank by points (NHL, MLS) or win percentage.
- ESPN hockey scoreboards carry no situation; power plays come from api-web.nhle.com/v1/score/now.
- MLB: ESPN gives balls, strikes, outs and runners; pitch locations and the batter's average come from the MLB Stats API.
- NDSU is in the Mountain West (FBS) in 2026: FBS scoreboard is groups=80.

## NHL API (api-web.nhle.com)
- **No explicit power-play or empty-net flags on goals.** Work them out from `situationCode` (away goalie, away skaters, home skaters, home goalie; `1551` = 5 on 5, `1541` = home short a skater, goalie digit `0` = empty net) and from a missing `goalieInNetId`.
- Penalties include the infraction (`descKey`) and minutes (`duration`).

## MLB Stats API
- **Pitch location, type, and speed:** yes (`pitchData.coordinates.pX/pZ`, `strikeZoneTop/Bottom`, `details.type`, `startSpeed`), plus the count on every pitch.
- **Home run distance:** yes (`hitData.totalDistance`, e.g. 411 ft).

## MNopedia
- Moved to mnhs.org. The daily page is `https://www.mnhs.org/mnopedia/thisday`: it loads, and today's entries are readable. robots.txt allows it.
- Terms: article text is either CC-BY-SA 4.0 or all rights reserved by its author. One fetch a day for a private home display is low risk. Show a source line ("MNOPEDIA").

## National Weather Service
- Shakopee is grid MPX/100,64. The nearest observation station is KFCM (Flying Cloud). Forecast, hourly, grid snowfall, and observations all work. Built in phase 1.

## Not checked yet
- **Pixoo:** ticker font readability, push rate, 300-push reset, 2.4 GHz. Needs the device. The `pixoo` library resets the counter every 32 pushes.
- **Stocks:** needs a Finnhub or Alpha Vantage key (phase 6).
- **ESPN live `situation`** (possession, down and distance, `isRedZone`): check during the next live NFL game.
