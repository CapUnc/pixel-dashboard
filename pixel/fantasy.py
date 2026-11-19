"""Sleeper fantasy football: leagues, matchups with live projections, standings, recaps, lineup warnings."""
import json
import logging
import math
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from .feeds import CENTRAL, Feed, _get
from .font import text_width
from .games import ESPN, clock_label

log = logging.getLogger(__name__)
DATA = Path(__file__).resolve().parent.parent / 'data'
SLEEPER = 'https://api.sleeper.app/v1'
PROJECTIONS = 'https://api.sleeper.app/projections/nfl/{season}/{week}?season_type=regular' + ''.join(
    f'&position[]={p}' for p in ('QB', 'RB', 'WR', 'TE', 'K', 'DEF'))
SLEEPER_TO_ESPN = {'WAS': 'WSH'}
OUT = {'Out', 'IR', 'Sus', 'PUP', 'NFI', 'COV'}  # injury statuses that mean the player won't play
FILLER = {'THE', 'A', 'AN', 'TO', 'OF', 'MY', 'IM', 'YOUR', 'OUR', 'DA', 'EL', 'LA', 'LE', 'MR', 'DR', 'ST', 'TEAM',
          'AND', 'FOR', 'WITH'}


# ---------- Names ----------

SHORT_WIDTH = 26  # pixels: half the screen, so two names sit side by side on the matchup slide


def short_name(name, width=SHORT_WIDTH):
    """A team name that fits `width` pixels without scrolling: the whole name if it fits, else its longest word
    that fits (ties go to the later word: puns usually end on the player, TO INFINITY AND BIJAN -> BIJAN),
    else the longest word without inner vowels (FLAVORTOWN -> FLVRTWN), cut to fit."""
    name = re.sub(r'(?<!\bM)([a-z])([A-Z])', r'\1 \2', name)  # HoLottaDubs -> Ho Lotta Dubs (but McSucks stays)
    words = [w for w in re.split(r'[\s\-/]+', re.sub(r"[^A-Za-z0-9 \-/]", '', name).upper()) if w]
    words = [w if w.isdigit() else w.rstrip('0123456789') for w in words]  # Millos1026 -> MILLOS
    words = [w for w in words if w and w not in FILLER and len(w) > 1] or ['TEAM']
    if text_width(' '.join(words)) <= width:
        return ' '.join(words)
    fits = [(len(w), i, w) for i, w in enumerate(words) if text_width(w) <= width and (len(w) > 2 or len(words) == 1)]
    if fits:
        return max(fits)[2]
    longest = max(words, key=len)
    option = longest[0] + re.sub('[AEIOU]', '', longest[1:])
    while text_width(option) > width:
        option = option[:-1]
    return option


def nicknames(names, width=SHORT_WIDTH):
    """Automatic short names for a league's teams; numbered when two would match."""
    bases = {k: short_name(v, width) for k, v in names.items()}
    out, seen = {}, {}
    for k, base in bases.items():
        if list(bases.values()).count(base) > 1:
            seen[base] = seen.get(base, 0) + 1
            n, b = str(seen[base]), base
            while text_width(b + n) > width:
                b = b[:-1]
            out[k] = b + n
        else:
            out[k] = base
    return out


def display_name(name):
    """A team name as the 3x5 font can draw it: caps, straight apostrophes, no emoji."""
    name = name.replace('\u2019', "'").replace('\u2018', "'").upper()
    return re.sub(r"[^A-Z0-9 .'!?&/+-]", '', name).replace('&', '+').strip() or 'TEAM'


def player_name(p):
    """J.JONES. Team defenses use the team abbreviation."""
    if not p:
        return '?'
    if p.get('position') == 'DEF':
        return f"{p.get('team', '')} D"
    last = re.sub(r'\s+(JR|SR|II|III|IV|V)\.?$', '', (p.get('last_name') or '').upper())
    return f"{(p.get('first_name') or ' ')[0].upper()}.{last}"


# ---------- Shared, slow-changing data ----------

_players = {}


def players(sport='nfl'):
    """Sleeper's player list (~15 MB), fetched once a day and slimmed down to what the display uses."""
    today = time.strftime('%Y-%m-%d')
    if _players.get(sport, {}).get('day') != today:
        cache = DATA / f'sleeper_players_{sport}.json'
        if cache.exists() and time.time() - cache.stat().st_mtime < 86400:
            slim = json.loads(cache.read_text())
        else:
            full = _get(f'{SLEEPER}/players/{sport}')
            slim = {pid: {k: p.get(k) for k in ('first_name', 'last_name', 'team', 'position', 'injury_status',
                                                 'fantasy_positions')} for pid, p in full.items()}
            cache.parent.mkdir(exist_ok=True)
            cache.write_text(json.dumps(slim))
        _players[sport] = {'day': today, 'data': slim}
    return _players[sport]['data']


def nfl_games(week=None):
    """Each NFL team's game state this week ('pre', 'in', 'post', or 'bye'), plus minutes left for live games."""
    # ask for Sleeper's week: ESPN's default scoreboard stays on last week until midweek
    board = _get(f'{ESPN}/football/nfl/scoreboard' + (f'?week={week}&seasontype=2' if week else ''))
    teams = {t['abbreviation']: {'state': 'bye', 'left': 0} for t in board.get('week', {}).get('teamsOnBye', [])}
    for e in board['events']:
        st = e['status']
        state = st['type']['state']
        left = 60.0 if state == 'pre' else 0.0
        if state == 'in':
            period, clock = st.get('period') or 1, st.get('clock') or 0
            left = max(0.0, (4 - period) * 15 + clock / 60) if period <= 4 else 0.0
        day = datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(CENTRAL).date()
        for c in e['competitions'][0]['competitors']:
            teams[c['team']['abbreviation']] = {'state': state, 'left': left, 'day': day}
    return teams


def game_for(player, games):
    team = SLEEPER_TO_ESPN.get(player.get('team'), player.get('team'))
    return games.get(team, {'state': 'bye', 'left': 0})


# ---------- Projections ----------

def scoring_key(league):
    rec = (league.get('scoring_settings') or {}).get('rec', 0)
    return 'pts_ppr' if rec >= 1 else 'pts_half_ppr' if rec >= 0.5 else 'pts_std'


def fetch_projections(season, week):
    """{player_id: stats} from Sleeper's undocumented projections endpoint."""
    return {p['player_id']: p.get('stats') or {} for p in _get(PROJECTIONS.format(season=season, week=week))}


def season_averages(league_id, week):
    """Fallback when projections fail: each player's average from this league's earlier weeks."""
    totals, counts = {}, {}
    for w in range(1, week):
        for m in _get(f'{SLEEPER}/league/{league_id}/matchups/{w}'):
            for pid, pts in (m.get('players_points') or {}).items():
                totals[pid] = totals.get(pid, 0) + pts
                counts[pid] = counts.get(pid, 0) + 1
    return {pid: totals[pid] / counts[pid] for pid in totals}


def side(m, proj, games, people):
    """One team's side of a matchup: points so far, live projection, players still to play."""
    points = m.get('players_points') or {}
    final = remaining = 0.0
    var, left, starters = 0.0, 0, []
    for pid in m.get('starters') or []:
        if pid in ('0', None):
            continue
        p = people.get(pid, {})
        g = game_for(p, games)
        scored, expect = points.get(pid, 0.0), proj(pid)
        if g['state'] == 'pre':
            rest = expect
        elif g['state'] == 'in':
            rest = expect * g['left'] / 60  # ponytail: linear by game time; good enough for a glance
        else:
            rest = 0.0
        if p.get('injury_status') in OUT and g['state'] == 'pre':
            rest = 0.0
        if g['state'] in ('pre', 'in'):
            left += 1
        final += scored + rest
        remaining += rest
        var += (0.6 * rest) ** 2  # ponytail: rough spread per player; a real model would use variance by position
        starters.append({'id': pid, 'name': player_name(p), 'points': scored,
                         'team': SLEEPER_TO_ESPN.get(p.get('team'), p.get('team'))})
    return {'roster': m['roster_id'], 'points': m.get('points') or 0.0, 'proj': final, 'left': left,
            'sd': math.sqrt(var), 'starters': starters}


def win_chance(a, b):
    """Chance side a outscores side b, treating the remaining points as normally distributed."""
    sd = math.hypot(a['sd'], b['sd'])
    diff = a['proj'] - b['proj']
    if sd < 0.01:
        return 1.0 if diff > 0 else 0.0 if diff < 0 else 0.5
    return 0.5 * (1 + math.erf(diff / (sd * math.sqrt(2))))


# ---------- Recap: last week's result, top 3 scorers, where the score ranked that week ----------

def recap(matchups, my_roster, people):
    mine = next((m for m in matchups if m['roster_id'] == my_roster), None)
    if not mine or not mine.get('matchup_id'):
        return None
    opp = next(m for m in matchups if m['matchup_id'] == mine['matchup_id'] and m['roster_id'] != my_roster)
    points = mine.get('players_points') or {}
    top = sorted((pid for pid in mine.get('starters') or [] if pid != '0'), key=lambda pid: -points.get(pid, 0))[:3]
    return {'me': mine['points'], 'opp': opp['points'], 'opp_roster': opp['roster_id'],
            'top': [(player_name(people.get(pid)), points.get(pid, 0)) for pid in top],
            'rank': 1 + sum((m['points'] or 0) > (mine['points'] or 0) for m in matchups), 'teams': len(matchups)}


# ---------- League lookup for the console ----------

def find_leagues(username):
    """All of a user's leagues this season, with every team and the user's team matched by owner."""
    user = _get(f'{SLEEPER}/user/{username}')
    if not user:
        raise ValueError('no Sleeper user by that name')
    found = []
    for sport in ('nfl', 'nba'):
        season = _get(f'{SLEEPER}/state/{sport}')['league_season']
        for lg in _get(f"{SLEEPER}/user/{user['user_id']}/leagues/{sport}/{season}") or []:
            users = {u['user_id']: u for u in _get(f"{SLEEPER}/league/{lg['league_id']}/users")}
            rosters = _get(f"{SLEEPER}/league/{lg['league_id']}/rosters")
            teams = {}
            for r in rosters:
                u = users.get(r['owner_id']) or {}
                teams[str(r['roster_id'])] = (u.get('metadata') or {}).get('team_name') or u.get('display_name') or \
                    f"Team {r['roster_id']}"
            mine = next((r['roster_id'] for r in rosters
                         if user['user_id'] in [r['owner_id']] + (r.get('co_owners') or [])), None)
            found.append({'id': lg['league_id'], 'name': lg['name'], 'sport': sport, 'roster': mine, 'teams': teams})
    return found


# ---------- The feed ----------

SETTLE = 2  # polls in a row that must agree before a matchup switches between live and over
_settled = {}  # (league id, week) -> {'over': bool, 'streak': int}


def settled_over(key, raw):
    """A matchup is over once neither side has a starter left to play (so the win chance is exactly 0 or 1, not a
    big lead rounded to 100%). Held steady: switching either way takes SETTLE polls in a row that agree, so one
    glitchy poll (a finished game briefly listed as live, a Sleeper hiccup) can't flip it."""
    s = _settled.setdefault(key, {'over': False, 'streak': 0})
    if raw == s['over']:
        s['streak'] = 0
    else:
        s['streak'] += 1
        if s['streak'] >= SETTLE:
            s['over'], s['streak'] = raw, 0
    return s['over']


def fetch_fantasy(settings):
    fs = settings['fantasy']
    leagues = [lg for lg in fs.get('leagues', []) if lg['sport'] == 'nfl' and lg.get('roster')]
    if not leagues:
        return None
    state = _get(f'{SLEEPER}/state/nfl')
    season, week = state['league_season'], max(1, state['week'])
    people, games = players(), nfl_games(week)
    try:
        projections = fetch_projections(season, week)
    except Exception as e:
        log.warning('Sleeper projections failed, using season averages: %s', e)
        projections = None
    out = {'week': week, 'leagues': [],
           'nfl_live': any(g['state'] == 'in' for g in games.values()),
           'week_started': any(g['state'] in ('in', 'post') for g in games.values()),
           'game_today': any(g.get('day') == datetime.now(CENTRAL).date() for g in games.values())}
    for cfg in leagues:
        lid = cfg['id']
        league = _get(f'{SLEEPER}/league/{lid}')
        rosters = _get(f'{SLEEPER}/league/{lid}/rosters')
        matchups = _get(f'{SLEEPER}/league/{lid}/matchups/{week}') or []
        key = scoring_key(league)
        if projections is not None:
            proj = lambda pid: (projections.get(pid) or {}).get(key, 0.0)  # noqa: E731
        else:
            averages = season_averages(lid, week)
            proj = lambda pid: averages.get(pid, 0.0)  # noqa: E731
        auto = nicknames(cfg['teams'])
        overrides = fs.get('nicknames', {}).get(lid, {})
        nick = {int(r): overrides.get(r) or auto[r] for r in cfg['teams']}  # fits without scrolling
        sides = {m['roster_id']: side(m, proj, games, people) for m in matchups}
        pairs = {}
        for m in matchups:
            if m.get('matchup_id'):
                pairs.setdefault(m['matchup_id'], []).append(sides[m['roster_id']])
        pairs = [p for p in pairs.values() if len(p) == 2]
        for a, b in pairs:
            a['win'] = win_chance(a, b)
            b['win'] = 1 - a['win']
        me = cfg['roster']
        standings = sorted(({'roster': r['roster_id'], 'wins': r['settings'].get('wins', 0),
                             'losses': r['settings'].get('losses', 0), 'ties': r['settings'].get('ties', 0),
                             'pf': r['settings'].get('fpts', 0) + r['settings'].get('fpts_decimal', 0) / 100,
                             'pa': r['settings'].get('fpts_against', 0) + r['settings'].get('fpts_against_decimal', 0) / 100}
                            for r in rosters), key=lambda t: (-t['wins'], -t['ties'], -t['pf']))
        warnings = []
        my_roster = next((r for r in rosters if r['roster_id'] == me), {})
        my_matchup = next((m for m in matchups if m['roster_id'] == me), {})
        for slot, pid in zip(league['roster_positions'], my_matchup.get('starters') or my_roster.get('starters') or []):
            if pid in ('0', None):
                warnings.append(f'{slot} EMPTY')
                continue
            p = people.get(pid, {})
            g = game_for(p, games)
            if g['state'] == 'bye':
                warnings.append(f'{player_name(p)} BYE')
            elif g['state'] == 'pre' and p.get('injury_status') in OUT:
                warnings.append(f"{player_name(p)} {p['injury_status'].upper()}")
        last = None
        if week > 1:
            last = recap(_get(f'{SLEEPER}/league/{lid}/matchups/{week - 1}') or [], me, people)
        mine = next(((a, b) if a['roster'] == me else (b, a) for a, b in pairs if me in (a['roster'], b['roster'])), None)
        over = bool(mine) and out['week_started'] and settled_over((lid, week), mine[0]['left'] == 0 == mine[1]['left'])
        out['leagues'].append({
            'id': lid, 'name': league['name'], 'me': me, 'nick': nick, 'pairs': pairs, 'mine': mine, 'over': over,
            'standings': standings, 'playoff_teams': league['settings'].get('playoff_teams', 0),
            'warnings': warnings, 'recap': last})
    return out


def fantasy_feed(settings):
    return Feed('Sleeper', lambda: fetch_fantasy(settings),
                lambda d: 60 if d and d['nfl_live'] else 300, stale_after=900)


def _sample_league(lid, name, me, nicks, week_scores):
    """Test-mode league: 12 teams, Matt's matchup close, a lineup warning, last week's recap."""
    sides = []
    for r, (pts, proj, left) in enumerate(week_scores, 1):
        sides.append({'roster': r, 'points': pts, 'proj': proj, 'left': left, 'sd': 12.0, 'starters': []})
    pairs = [(sides[k], sides[k + 1]) for k in range(0, len(sides), 2)]
    for a, b in pairs:
        a['win'] = win_chance(a, b)
        b['win'] = 1 - a['win']
    mine = next(((a, b) if a['roster'] == me else (b, a) for a, b in pairs if me in (a['roster'], b['roster'])))
    standings = [{'roster': r, 'wins': 7 - (r % 7), 'losses': r % 7, 'ties': 0, 'pf': 900 - r * 21.3,
                  'pa': 760 + r * 9.7} for r in range(1, 13)]
    return {'id': lid, 'name': name, 'me': me, 'nick': dict(enumerate(nicks, 1)),
            'pairs': pairs, 'mine': mine,
            'standings': standings, 'playoff_teams': 6, 'warnings': ['J.JEFFERSON OUT', 'FLEX EMPTY'],
            'recap': {'me': 112.58, 'opp': 98.4, 'opp_roster': 2, 'top': [('B.TUTEN', 24.7), ('J.SMITH-NJIGBA', 21.3),
                      ('S.DARNOLD', 18.9)], 'rank': 3, 'teams': 12}}


SAMPLE = {'week': 8, 'nfl_live': True, 'week_started': True, 'game_today': True, 'leagues': [
    _sample_league('s1', 'Packers Suck', 7, ['CLEVER', 'GROUND', 'MILLOS', 'HOLOTT', 'TOUGH', 'INFINI', 'ROOTIN',
                                            'FRIEND', 'DEVMAR', 'CANT', 'COOLBR', 'MAYOR'],
                   [(88.2, 121.4, 3), (101.6, 117.0, 2), (64.3, 99.8, 5), (120.1, 131.2, 1), (77.0, 102.5, 4),
                    (93.4, 110.9, 3), (104.7, 126.3, 2), (98.1, 119.8, 3), (55.2, 92.0, 6), (131.9, 140.2, 1),
                    (80.0, 98.3, 4), (72.6, 101.1, 4)]),
    _sample_league('s2', 'Empire League', 1, ['NEIGHB', 'MCKINN', 'HUNGRY', '5050', 'VAGITA', 'ERICPI', 'MIGHT',
                                             'MEXICO', 'TLG', 'XTMAIN', 'VERY', 'TANKIN'],
                   [(118.5, 134.6, 2), (87.3, 129.9, 4)] + [(90.0 + k, 110.0 + k, 3) for k in range(10)]),
]}


# ---------- Basketball: points league with lock-in ----------
# Sleeper's public data doesn't say which players are locked in, but its points follow the locks: a locked starter keeps
# his locked game, an unlocked one shows his latest game (switching the moment his next game tips off).

HOOPS_PROJ = 'https://api.sleeper.app/projections/nba/{season}/{week}?season_type=regular'
SLEEPER_TO_ESPN_NBA = {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}
BOX = {'PTS': 'pts', 'REB': 'reb', 'AST': 'ast', 'STL': 'stl', 'BLK': 'blk', 'TO': 'to'}
# The fouls Sleeper charges a player, checked against its weekly stats: not flopping, defensive 3 seconds or delay
TECHS = {'Technical Foul', 'Double Technical Foul'}


def fouls(plays):
    """{ESPN athlete id: {'tf': n, 'ff': n}} from a game's plays: the box score has no technicals or flagrants.
    ESPN can log a double technical and then one of its players' technicals again at the same moment, so a player
    counts once per kind at any one moment."""
    out, seen = {}, set()
    for p in plays:
        kind = (p.get('type') or {}).get('text', '')
        stat = 'tf' if kind in TECHS else 'ff' if kind.startswith('Flagrant Foul') else None
        for who in p.get('participants') or [] if stat else []:
            pid = str((who.get('athlete') or {}).get('id'))
            moment = (pid, stat, (p.get('period') or {}).get('number'), (p.get('clock') or {}).get('displayValue'))
            if moment not in seen:
                seen.add(moment)
                row = out.setdefault(pid, {'tf': 0, 'ff': 0})
                row[stat] += 1
    return out


def hoops_points(stats, scoring):
    """One game's fantasy points under the league's scoring, with double- and triple-double bonuses."""
    total = sum(scoring.get(k, 0) * stats.get(k, 0) for k in ('pts', 'reb', 'ast', 'stl', 'blk', 'to', 'tpm', 'tf', 'ff'))
    tens = sum(stats.get(k, 0) >= 10 for k in ('pts', 'reb', 'ast', 'stl', 'blk'))
    return total + scoring.get('dd', 0) * (tens >= 2) + scoring.get('td', 0) * (tens >= 3)


def _key(name):
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()  # Diabaté -> diabate
    return re.sub(r'[^a-z]', '', re.sub(r'\s+(jr|sr|ii|iii|iv)\.?$', '', name))


def _key_upper(name):
    return unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().upper()


def nba_today(day):
    """Today's NBA games by ESPN team: state, share of the game played, clock (Q3 4:12) and box-score stats by
    player name."""
    teams = {}
    for e in _get(f"{ESPN}/basketball/nba/scoreboard?dates={day.replace('-', '')}")['events']:
        st = e['status']
        state, period, clock = st['type']['state'], st.get('period') or 0, st.get('clock') or 0
        played = 1.0 if state == 'post' else 0.0 if state == 'pre' else \
            min(1.0, ((min(period, 4) - 1) * 12 + 12 - clock / 60) / 48) if period <= 4 else 1.0
        box = {}
        if state != 'pre':
            summary = _get(f"{ESPN}/basketball/nba/summary?event={e['id']}")
            fouled = fouls(summary.get('plays') or [])
            for t in summary.get('boxscore', {}).get('players', []):
                labels = t['statistics'][0]['labels']
                for a in t['statistics'][0]['athletes']:
                    if not a.get('stats'):
                        continue
                    row = dict(zip(labels, a['stats']))
                    stats = {BOX[k]: float(row[k]) for k in BOX if row.get(k, '').lstrip('-').isdigit()}
                    stats['tpm'] = float(row.get('3PT', '0-0').split('-')[0] or 0)
                    stats.update(fouled.get(str(a['athlete'].get('id')), {}))
                    box[_key(a['athlete']['displayName'])] = stats
        for c in e['competitions'][0]['competitors']:
            teams[c['team']['abbreviation']] = {'state': state, 'played': played, 'box': box,
                                                'clock': clock_label('basketball', period, st.get('displayClock', ''),
                                                                     st['type'].get('shortDetail', '')) if state == 'in' else ''}
    return teams


def fetch_hoops(settings, today=None):
    fs = settings['fantasy']
    leagues = [lg for lg in fs.get('leagues', []) if lg['sport'] == 'nba' and lg.get('roster')]
    if not leagues:
        return None
    today = today or time.strftime('%Y-%m-%d')
    state = _get(f'{SLEEPER}/state/nba')
    season, week = state['league_season'], max(1, state['week'])
    people, games = players('nba'), nba_today(today)
    projections = _get(HOOPS_PROJ.format(season=season, week=week)) or []
    out = {'week': week, 'live': any(g['state'] == 'in' for g in games.values()), 'leagues': []}
    for cfg in leagues:
        lid, me = cfg['id'], cfg['roster']
        league = _get(f'{SLEEPER}/league/{lid}')
        scoring = league.get('scoring_settings') or {}
        matchups = _get(f'{SLEEPER}/league/{lid}/matchups/{week}') or []
        mine = next((m for m in matchups if m['roster_id'] == me), None)
        if not mine:
            continue
        opp = next((m for m in matchups if m.get('matchup_id') and m['matchup_id'] == mine.get('matchup_id')
                    and m['roster_id'] != me), None)

        def record(roster_id):
            """(W-L record, average points a week) from the league's rosters."""
            r = next((x for x in rosters if x['roster_id'] == roster_id), None)
            st = (r or {}).get('settings') or {}
            games_played = (st.get('wins') or 0) + (st.get('losses') or 0) + (st.get('ties') or 0)
            pts = (st.get('fpts') or 0) + (st.get('fpts_decimal') or 0) / 100
            wl = f"{st.get('wins') or 0}-{st.get('losses') or 0}" + (f"-{st['ties']}" if st.get('ties') else '')
            return wl, pts / games_played if games_played else 0.0

        rosters = _get(f'{SLEEPER}/league/{lid}/rosters') or []
        starters = set(mine.get('starters') or [])
        def today_rows(pids, starters, week_points):
            """Today's line for each of these players who has a game today. week_points: Sleeper's points this week
            per player, non-zero once a game counts for him (locked, or his latest game)."""
            out_rows = []
            for pid in pids:
                p = people.get(pid)
                if not p:
                    continue
                last = re.sub(r'\s+(JR|SR|II|III|IV)\.?$', '', _key_upper(p.get('last_name') or '?'))
                dates = sorted(x['date'] for x in projections if x['player_id'] == pid)
                proj = next((hoops_points(x['stats'], scoring) for x in projections
                             if x['player_id'] == pid and x['date'] == today), None)
                g = games.get(SLEEPER_TO_ESPN_NBA.get(p.get('team'), p.get('team')))
                if proj is None and not g:
                    continue  # no game today
                g = g or {'state': 'pre', 'played': 0.0, 'box': {}}
                stats = g['box'].get(_key(f"{p.get('first_name', '')} {p.get('last_name', '')}"))
                left = sum(d > today for d in dates)  # after tonight's (to do 23)
                out_rows.append({'id': pid, 'name': last, 'state': g['state'], 'clock': g.get('clock', ''),
                                 'played': g['played'], 'pts': hoops_points(stats, scoring) if stats else None,
                                 'proj': proj or 0.0, 'left': left, 'starter': pid in starters,
                                 'out': p.get('injury_status') in OUT, 'counted': bool(week_points.get(pid))})
            return out_rows

        rows = today_rows(list(mine.get('starters') or []) +
                          [x for x in mine.get('players') or [] if x not in starters], starters,
                          mine.get('players_points') or {})
        opp_rows = today_rows((opp or {}).get('starters') or [], set((opp or {}).get('starters') or []),
                              (opp or {}).get('players_points') or {})
        nick = {int(r): fs.get('nicknames', {}).get(lid, {}).get(r) or n for r, n in nicknames(cfg['teams']).items()}
        (my_wl, my_avg), (opp_wl, opp_avg) = record(me), record((opp or {}).get('roster_id'))
        out['leagues'].append({'id': lid, 'name': league['name'], 'me': me, 'nick': nick, 'players': rows,
                               'opp_players': opp_rows,
                               'my_pts': mine.get('points') or 0.0, 'opp_pts': (opp or {}).get('points') or 0.0,
                               'my_record': my_wl, 'opp_record': opp_wl, 'my_avg': my_avg, 'opp_avg': opp_avg,
                               'opp': (opp or {}).get('roster_id')})
    return out


def big_beat(row, pct):
    """Beat (+1, +2 when big) or miss (-1, -2) against projection; for a live game, against its pace so far."""
    if row['pts'] is None or not row['proj']:
        return 0
    if row['state'] == 'in' and row['played'] < 0.25:
        return 0  # one early basket isn't a pace: no verdict until a quarter of the game is gone
    expect = row['proj'] * (row['played'] if row['state'] == 'in' else 1)
    if not expect:
        return 0
    ratio = row['pts'] / expect - 1
    return (2 if ratio >= pct else 1) if ratio > 0 else (-2 if ratio <= -pct else -1) if ratio < 0 else 0


def hoops_feed(settings):
    return Feed('Sleeper NBA', lambda: fetch_hoops(settings), lambda d: 60 if d and d['live'] else 600,
                stale_after=1200)


HOOPS_SAMPLE = {'week': 2, 'live': True, 'leagues': [{
    'id': 'h1', 'name': 'Luther basketball 2', 'me': 10, 'nick': {10: 'MATT', 4: 'HOOPS'}, 'opp': 4,
    'my_pts': 425.4, 'opp_pts': 398.1, 'my_record': '1-0', 'opp_record': '0-1', 'my_avg': 512.3, 'opp_avg': 470.8,
    'opp_players': [{'id': '9', 'name': 'TATUM', 'state': 'in', 'clock': 'Q3 4:12', 'played': 0.6, 'pts': 41.0, 'proj': 44.0,
                     'left': 2, 'starter': True, 'out': False},
                    {'id': '10', 'name': 'LARSSON', 'state': 'post', 'clock': '', 'played': 1.0, 'pts': 30.0, 'proj': 25.0,
                     'left': 1, 'starter': True, 'out': False}],
    'players': [
        {'id': '1', 'name': 'EDWARDS', 'state': 'post', 'played': 1.0, 'pts': 58.2, 'proj': 41.0, 'left': 2, 'out': False},
        {'id': '2', 'name': 'FLAGG', 'state': 'in', 'clock': 'Q3 4:12', 'played': 0.6, 'pts': 38.4, 'proj': 36.0, 'left': 3, 'out': False},
        {'id': '3', 'name': 'GOBERT', 'state': 'in', 'clock': 'Q3 4:12', 'played': 0.5, 'pts': 14.0, 'proj': 30.2, 'left': 2, 'out': False},
        {'id': '4', 'name': 'MORANT', 'state': 'pre', 'played': 0.0, 'pts': None, 'proj': 38.4, 'left': 3, 'out': True},
        {'id': '5', 'name': 'BRUNSON', 'state': 'pre', 'played': 0.0, 'pts': None, 'proj': 40.7, 'left': 3, 'out': False},
        {'id': '6', 'name': 'JOKIC', 'state': 'post', 'played': 1.0, 'pts': 61.0, 'proj': 63.0, 'left': 1, 'out': False},
        {'id': '7', 'name': 'MOBLEY', 'state': 'pre', 'played': 0.0, 'pts': None, 'proj': 33.0, 'left': 2, 'out': False}]}]}
