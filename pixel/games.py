"""Followed teams, live games and championships from ESPN (power plays from the NHL, pitches from MLB).
Every poll of a live game is recorded for test-mode replay."""
import json
import logging
import re
import time
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from datetime import datetime, timedelta
from pathlib import Path

import requests

from . import alerts, recorder
from .feeds import CENTRAL, Feed, _get

log = logging.getLogger(__name__)

ESPN = 'https://site.api.espn.com/apis/site/v2/sports'
ESPN_V3 = 'https://site.api.espn.com/apis/site/v3/sports'


@dataclass(frozen=True)
class Team:
    key: str
    name: str
    league: str  # ESPN path, e.g. football/nfl
    abbr: str
    sport: str
    tier: str  # default: live, digest or off
    espn_id: str = ''
    query: str = ''  # scoreboard parameters; several separated by | are tried in order
    short: str = ''  # name on the team page, short enough not to scroll
    added: bool = False  # followed from the console (to do 41): alerts only while set to Live


TEAMS = [
    Team('vikings', 'Vikings', 'football/nfl', 'MIN', 'football', 'live', '16', short='VIKINGS'),
    Team('packers', 'Packers', 'football/nfl', 'GB', 'football', 'live', '9', short='PACKERS'),  # same tier as the Vikings
    Team('twins', 'Twins', 'baseball/mlb', 'MIN', 'baseball', 'live', '9', short='TWINS'),
    Team('wolves', 'Timberwolves', 'basketball/nba', 'MIN', 'basketball', 'live', '16', short='WOLVES'),
    Team('mnufc', 'Minnesota United', 'soccer/usa.1', 'MIN', 'soccer', 'digest', '17362', short='MNUFC'),
    Team('lynx', 'Lynx', 'basketball/wnba', 'MIN', 'basketball', 'digest', '8', short='LYNX'),
    Team('wild', 'Wild', 'hockey/nhl', 'MIN', 'hockey', 'live', '30', short='WILD'),  # Matt moved the Wild up to Live
    # NDSU moved to the FBS (Mountain West) in 2026: check the FBS scoreboard, then FCS
    Team('ndsu', 'NDSU Bison', 'football/college-football', 'NDSU', 'football', 'digest', '2449',
         'groups=80|groups=81', short='NDSU'),
]
TIERS = ('live', 'digest', 'off')

# The final of every league followed gets live treatment, whoever plays. Matched against ESPN's game notes.
# ponytail: the MLS Cup note wording is a best guess until that game appears; check in December
FCS_TITLE = r'FCS Championship(?!.*(Round|Quarter|Semi))'
CHAMPIONSHIPS = [
    ('nfl', 'football/nfl', 'football', r'Super Bowl', ''),
    ('mlb', 'baseball/mlb', 'baseball', r'World Series', ''),
    ('nba', 'basketball/nba', 'basketball', r'NBA Finals', ''),
    ('nhl', 'hockey/nhl', 'hockey', r'Stanley Cup Final', ''),
    ('mls', 'soccer/usa.1', 'soccer', r'MLS Cup(?! Playoffs)', ''),
    ('wnba', 'basketball/wnba', 'basketball', r'WNBA Finals', ''),
]


@lru_cache
def college_division(espn_id):
    """(conference name, is FCS) for a college football team, from ESPN: ('Mountain West', False).
    ponytail: cached until restart; conferences change at most once a year."""
    team = _get(f'{ESPN}/football/college-football/teams/{espn_id}')['team']
    conference = (team.get('standingSummary') or '').partition(' in ')[2]
    return conference, ((team.get('groups') or {}).get('parent') or {}).get('id') == '81'


# Each followed college football team adds its conference title game and its division's national title game.
for _t in TEAMS:
    if 'college' in _t.league:
        CHAMPIONSHIPS += [
            (f'{_t.key}conf', _t.league, 'football',
             lambda t=_t: re.escape(college_division(t.espn_id)[0]) + r' Championship', 'groups=80|groups=81'),
            (f'{_t.key}title', _t.league, 'football',
             lambda t=_t: FCS_TITLE if college_division(t.espn_id)[1] else r'College Football Playoff National Championship',
             'groups=80|groups=81')]

# ---------- Teams followed from the console (to do 41) ----------

SETTINGS = Path(__file__).resolve().parent.parent / 'data' / 'settings.json'
LEAGUE_SHORT = {'football/nfl': 'nfl', 'baseball/mlb': 'mlb', 'basketball/nba': 'nba', 'soccer/usa.1': 'mls',
                'basketball/wnba': 'wnba', 'hockey/nhl': 'nhl', 'football/college-football': 'ncf'}


def follow_team(f):
    """A followed team from the settings ({key, league, id, abbr, name, short, until}) as a Team."""
    return Team(f['key'], f['name'], f['league'], f['abbr'], f['league'].split('/')[0], 'live', f['id'],
                'groups=80|groups=81' if 'college' in f['league'] else '', f['short'], added=True)


def load_follows(path=SETTINGS):
    """Read at start-up: following or unfollowing a team saves and restarts the service."""
    try:
        follows = json.loads(path.read_text()).get('follows') or []
    except (OSError, ValueError):
        return []
    have = {(t.league, t.espn_id) for t in TEAMS}
    return [follow_team(f) for f in follows if f.get('league') in LEAGUE_SHORT and (f['league'], f['id']) not in have]


@lru_cache
def league_teams(league):
    """Every team in a league, for the console's Follow a team list. ponytail: cached until restart."""
    if league not in LEAGUE_SHORT:
        raise ValueError('no such league')
    teams = _get(f'{ESPN}/{league}/teams?limit=1000')['sports'][0]['leagues'][0]['teams']
    return sorted(({'id': t['team']['id'], 'abbr': t['team']['abbreviation'],
                    'name': t['team'].get('shortDisplayName') or t['team']['displayName'],
                    'full': t['team']['displayName']} for t in teams), key=lambda t: t['full'])


def next_game(league, espn_id):
    """(game id, start) of a team's next game, or the one on now."""
    events = _get(f'{ESPN}/{league}/teams/{espn_id}/schedule').get('events', [])
    todo = sorted((e for e in events if not e['competitions'][0]['status']['type']['completed']), key=lambda e: e['date'])
    if not todo:
        raise ValueError('that team has no game coming up')
    return todo[0]['id'], datetime.fromisoformat(todo[0]['date'].replace('Z', '+00:00')).timestamp()


def live_from_scoreboard(league, board):
    """The games on right now in one league's scoreboard, for the console's Live games list (to do 64)."""
    out = []
    for e in board.get('events', []):
        comp = e['competitions'][0]
        if comp['status']['type']['state'] != 'in':
            continue
        sides = sorted(comp['competitors'], key=lambda c: c['homeAway'] != 'away')  # away first, as ESPN writes it
        out.append({'league': league, 'league_name': LEAGUE_SHORT[league].upper(), 'game': e['id'],
                    'status': comp['status'].get('type', {}).get('shortDetail', ''),
                    'teams': [{'id': c['team']['id'], 'abbr': c['team']['abbreviation'], 'score': str(c.get('score') or 0),
                               'name': c['team'].get('shortDisplayName') or c['team']['displayName'],
                               'followed': any(t.league == league and t.espn_id == c['team']['id'] for t in TEAMS)}
                              for c in sides]})
    return out


def live_games():
    """Every game on now across the leagues the board knows (ESPN's scoreboards, all asked at once)."""
    from concurrent.futures import ThreadPoolExecutor

    def one(league):
        try:
            q = '?groups=80' if 'college' in league else ''  # college football: all of the FBS, not just the top 25
            return live_from_scoreboard(league, _get(f'{ESPN}/{league}/scoreboard{q}'))
        except Exception as e:
            log.warning('live games: %s scoreboard failed: %s', league, e)
            return []
    with ThreadPoolExecutor(len(LEAGUE_SHORT)) as pool:
        return [g for games in pool.map(one, LEAGUE_SHORT) for g in games]


TEAMS += load_follows()  # after the championships: an added college team doesn't add its conference's title game

REGULATION = {'football': 4, 'basketball': 4, 'hockey': 3, 'soccer': 2, 'baseball': 9}
LEAGUES = {'l:28': 'nfl', 'l:46': 'nba', 'l:59': 'wnba', 'l:90': 'nhl', 'l:10': 'mlb', 'l:23': 'ncf', 'l:770': 'mls'}


def _clock_secs(clock):
    minutes, _, secs = (clock or '0').replace("'", '').rpartition(':')
    try:
        return int(minutes or 0) * 60 + float(secs or 0)
    except ValueError:
        return 0.0


# ---------- Labels ----------

EVENT_WORDS = [(r' - Game (\d+)', r' G\1'), (r'College Football Playoff National Championship', 'CFP TITLE GAME'),
               (r'Stanley Cup Final', 'STANLEY CUP'), (r'Championship', 'TITLE'), (r'Semifinals', 'SEMIS'),
               (r'Quarterfinals', 'QUARTERS'), (r'First Round', 'RD 1'), (r'Second Round', 'RD 2')]


def event_label(note):
    """ESPN's game note, short: 'World Series - Game 7' -> 'WORLD SERIES G7', 'Big Ten Championship' -> 'BIG TEN TITLE'."""
    for pattern, short in EVENT_WORDS:
        note = re.sub(pattern, short, note or '')
    return note.upper()


def series_label(summary):
    """'NY leads series 2-1' -> 'NY LEADS 2-1', 'LAD win series 4-3' -> 'LAD WINS 4-3', 'Series tied 2-2' as is."""
    m = re.match(r'(\S+) (wins?|leads) series (\S+)', summary or '')
    if m:
        return f"{m[1]} {'LEADS' if m[2] == 'leads' else 'WINS'} {m[3]}".upper()
    return (summary or '').upper()


def clock_label(sport, period, clock, detail):
    """What goes between the logos: Q3 4:12, P2 12:41, TOP 7, 67', HALF, END Q3, OT, SO."""
    d = (detail or '').upper()
    if sport == 'baseball':
        m = re.match(r'(TOP|BOT|BOTTOM|MID|MIDDLE|END) (\d+)', d)
        return f"{m.group(1)[:3]} {m.group(2)}" if m else d[:7]
    if sport == 'soccer':
        if d in ('HT', 'HALFTIME') or d.startswith('HALF'):
            return 'HT'
        return (clock or '').replace("'+", '+')
    if d.startswith('HALF'):
        return 'HALF'
    reg = REGULATION[sport]
    q = f"{'P' if sport == 'hockey' else 'Q'}{period}" if period <= reg else \
        ('OT' if period == reg + 1 else f'{period - reg}OT')
    if sport == 'hockey' and re.search(r'\bSO\b|SHOOTOUT', d):
        return 'SO'
    if d.startswith('END'):
        return f'END {q}'
    return f'{q} {clock}'


def final_label(sport, period, detail):
    reg = REGULATION[sport]
    if sport == 'hockey' and re.search(r'\bSO\b|SHOOTOUT', (detail or '').upper()):
        return 'FINAL SO'
    if sport == 'baseball' or period <= reg:
        return 'FINAL'
    return 'FINAL OT' if period == reg + 1 else f'FINAL {period - reg}OT'


# ---------- Penalty shootouts (to do 34) ----------

SO_ROUNDS = {'soccer': 5, 'hockey': 3}


def shootout(raw, sport, left, right, started=False):
    """A shootout kick by kick: {'kicks': [{'id', 'side', 'name', 'scored', 'how'}], 'left': [True, False..],
    'right': [...], 'rounds': 5 or 3, 'score': (2, 1), 'next': 'left', 'right' or None}. Soccer from the summary's
    shootout list (in kick order by id); hockey from the SO period's shots ('saved by', 'Missed', 'Goal'). None when
    there's no shootout. ponytail: ESPN's soccer list only says scored or not, so a soccer miss reads MISSED."""
    s = (raw or {}).get('summary') or {}
    side = {str(left['id']): 'left', str(right['id']): 'right'}
    kicks = []
    if sport == 'soccer':
        shots = [(int(sh['id']) if str(sh.get('id', '')).isdigit() else 0, str(team.get('id')), sh)
                 for team in s.get('shootout') or [] for sh in team.get('shots') or []]
        for _, tid, sh in sorted(shots, key=lambda x: x[0]):
            kicks.append({'id': str(sh.get('id')), 'side': side.get(tid), 'name': alerts.short_name(sh.get('player')),
                          'scored': bool(sh.get('didScore')), 'how': 'SCORES' if sh.get('didScore') else 'MISSED'})
    elif sport == 'hockey':
        for p in s.get('plays') or []:
            if (p.get('period') or {}).get('displayValue') != 'SO' or not p.get('shootingPlay'):
                continue
            who = next((x['athlete'].get('displayName') for x in p.get('participants') or []
                        if x.get('type') == 'shooter'), None) or \
                ((p.get('participants') or [{}])[0].get('athlete') or {}).get('displayName', '')
            text = (p.get('text') or '').lower()
            kicks.append({'id': str(p.get('id')), 'side': side.get(str((p.get('team') or {}).get('id'))),
                          'name': alerts.short_name(who), 'scored': bool(p.get('scoringPlay')),
                          'how': 'SCORES' if p.get('scoringPlay') else 'SAVED' if 'saved by' in text else 'MISSED'})
    kicks = [k for k in kicks if k['side']]
    if not kicks and not started:
        return None
    tally = {sd: [k['scored'] for k in kicks if k['side'] == sd] for sd in ('left', 'right')}
    return {'kicks': kicks, **tally, 'rounds': SO_ROUNDS[sport], 'score': (sum(tally['left']), sum(tally['right'])),
            'next': ('right' if kicks[-1]['side'] == 'left' else 'left') if kicks else None}


def so_winner(game):
    """'left' or 'right': who won a game that went to a shootout (the scores are level in soccer)."""
    so = game.get('shootout')
    if not so or not game.get('over') or so['score'][0] == so['score'][1]:
        return None
    return 'left' if so['score'][0] > so['score'][1] else 'right'


# ---------- Win probability (basketball; football reads its own from the play) ----------

def latest_win_prob(summary):
    """The home side's win chance after the newest play in ESPN's summary, or None."""
    plays = {p['id']: p for p in (summary or {}).get('plays') or []}
    points = [(int(plays[w['playId']].get('sequenceNumber') or 0), w['homeWinPercentage'])
              for w in (summary or {}).get('winprobability') or [] if w.get('playId') in plays]
    return max(points)[1] if points else None


def current_win_prob(summary, period, clock, home_score, away_score):
    """(home win chance for the newest play, whether it reflects the current score), or None.
    ESPN's list isn't always in play order. Its play feed often trails the scoreboard by a few points late in
    games (free throws, reviews): then the number is still shown, marked not current. When the play's period
    or clock is off, the number is garbage (seen in OT: every play stamped 5:00, chance pinned at 99.9%)."""
    plays = {p['id']: p for p in summary.get('plays') or []}
    points = [(int(plays[w['playId']].get('sequenceNumber') or 0), w) for w in summary.get('winprobability') or []
              if w['playId'] in plays]
    if not points:
        return None
    _, newest = max(points, key=lambda pw: pw[0])
    play = plays[newest['playId']]
    if play['period']['number'] != period or abs(_clock_secs(play['clock']['displayValue']) - _clock_secs(clock)) > 60:
        return None
    current = (play.get('homeScore'), play.get('awayScore')) == (home_score, away_score)
    return newest['homeWinPercentage'], current


# ---------- Fetching ----------

def _season_span(board):
    """(first, last) game day of the league's current season from ESPN's calendar, as ISO dates."""
    cal = (board.get('leagues') or [{}])[0].get('calendar') or []
    if cal and isinstance(cal[0], dict):  # college football lists season parts with start and end dates
        parts = [c for c in cal if c.get('label') in ('Regular Season', 'Postseason')] or cal
        return parts[0].get('startDate', '')[:10], parts[-1].get('endDate', '')[:10]
    return (cal[0][:10], cal[-1][:10]) if cal else (None, None)


def _mlb_detail(event):
    """The live at-bat from MLB's own feed (pitch locations, speeds, runners), matched to ESPN's game."""
    abbrs = {c['team']['abbreviation'] for c in event['competitions'][0]['competitors']}
    day = datetime.fromisoformat(event['date'].replace('Z', '+00:00')).astimezone(CENTRAL).date()
    sched = requests.get(f'https://statsapi.mlb.com/api/v1/schedule?sportId=1&date={day}&hydrate=team',
                         timeout=15).json()
    pk = next((g['gamePk'] for d in sched.get('dates', []) for g in d['games']
               if {g['teams'][s]['team'].get('abbreviation') for s in ('away', 'home')} == abbrs), None)
    if not pk:
        return None
    feed = requests.get(f'https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live', timeout=15).json()
    plays = feed['liveData']['plays']
    current = plays.get('currentPlay') or {}
    batter = (current.get('matchup') or {}).get('batter', {}).get('id')
    players = {**feed['liveData']['boxscore']['teams']['away']['players'],
               **feed['liveData']['boxscore']['teams']['home']['players']}
    avg = (players.get(f'ID{batter}', {}).get('seasonStats', {}).get('batting') or {}).get('avg')
    line = feed['liveData']['linescore']
    return {'pk': pk, 'current': current, 'offense': line.get('offense', {}), 'batter_avg': avg,
            'linescore': {k: line.get(k) for k in ('teams', 'innings', 'inningState')},
            'box': {k: _box_lines(feed['liveData']['boxscore']['teams'][k]) for k in ('away', 'home')}}


def _box_lines(team):
    """One team's pitcher now (name, IP K ER) and best hitter tonight (name, 2-3 HR 2RBI)."""
    players = team.get('players') or {}
    out = {}
    if team.get('pitchers'):
        p = players.get(f"ID{team['pitchers'][-1]}") or {}
        s = (p.get('stats') or {}).get('pitching') or {}
        out['pitcher'] = (mlb_name(p.get('person', {}).get('fullName', '')),
                          f"{s.get('inningsPitched', '0.0')}IP {s.get('strikeOuts', 0)}K {s.get('earnedRuns', 0)}ER")
    hitters = [players.get(f'ID{i}') or {} for i in team.get('batters') or []]
    stats = [((h.get('stats') or {}).get('batting') or {}, h) for h in hitters]
    stats = [(s, h) for s, h in stats if s.get('atBats') or s.get('rbi')]
    if stats:
        s, h = max(stats, key=lambda x: (x[0].get('homeRuns', 0) * 3 + x[0].get('hits', 0) + x[0].get('rbi', 0),
                                          x[0].get('hits', 0)))
        hr, rbi = s.get('homeRuns', 0), s.get('rbi', 0)
        line = f"{s.get('hits', 0)}-{s.get('atBats', 0)}" + (f" {hr if hr > 1 else ''}HR" if hr else '') + \
            (f" {rbi}RBI" if rbi else '')
        out['hitter'] = (mlb_name(h.get('person', {}).get('fullName', '')), line)
    return out


def mlb_name(full):
    """Yandy Díaz -> Y.DIAZ, Victor Mesa Jr. -> V.MESA"""
    words = unicodedata.normalize('NFKD', full).encode('ascii', 'ignore').decode().upper().split()
    words = [w for w in words if w.rstrip('.') not in ('JR', 'SR', 'II', 'III', 'IV')] or ['']
    return f'{words[0][0]}.{words[-1]}' if len(words) > 1 else words[0]


def _nhl_situation(event):
    """Power-play state from the NHL's own scoreboard, matched to ESPN's game by team abbreviations."""
    abbrs = {c['team']['abbreviation'] for c in event['competitions'][0]['competitors']}
    games = requests.get('https://api-web.nhle.com/v1/score/now', timeout=15).json().get('games', [])
    game = next((g for g in games if {g['awayTeam']['abbrev'], g['homeTeam']['abbrev']} == abbrs), None)
    return game and game.get('situation')


def fetch_game_raw(league, pick, query=''):
    """Raw data for one game today: ESPN's scoreboard event and trimmed summary, the other games' scores,
    the league's season span, and sport extras. This is exactly what gets recorded for replay."""
    sport_of = {'football': 'football', 'basketball': 'basketball', 'hockey': 'hockey', 'soccer': 'soccer',
                'baseball': 'baseball'}[league.split('/')[0]]
    board = event = None
    for q in query.split('|'):
        b = _get(f"{ESPN}/{league}/scoreboard{'?' + q if q else ''}")
        board = board or b
        event = next((e for e in b['events'] if pick(e)), None)
        if event:
            board = b
            break
    events = board['events']
    raw = {'event': event, 'summary': None,
           'season': _season_span(board)}
    if event and event['status']['type']['state'] in ('in', 'post'):  # post: leaders for the final summary
        raw['summary'] = recorder.trim_summary(_get(f"{ESPN}/{league}/summary?event={event['id']}"))
    if event and event['status']['type']['state'] == 'in':
        try:
            if sport_of == 'baseball':
                raw['mlb'] = _mlb_detail(event)
            elif sport_of == 'hockey':
                raw['nhl'] = _nhl_situation(event)
        except requests.RequestException:
            pass  # extras are nice to have; the ESPN view still works
    return raw


# ---------- Parsing ----------

def league_of(event):
    uid = event.get('uid', '')  # e.g. s:20~l:28~e:401873009 (football, NFL)
    return LEAGUES.get(next((p for p in uid.split('~') if p.startswith('l:')), ''), 'team')


def in_season(span, today):
    """From 7 days before a league's first game to 7 days after its last (the championship)."""
    first, last = span or (None, None)
    if not first or not last:
        return True  # can't tell: don't hide the team
    return (datetime.fromisoformat(first).date() - timedelta(days=7) <= today
            <= datetime.fromisoformat(last).date() + timedelta(days=7))


def close_late(game):
    """Late and close enough that a digest team gets the live slide."""
    margin = abs(game['left']['score'] - game['right']['score'])
    p, secs, sport = game['period'], _clock_secs(game['clock']), game['sport']
    if sport == 'football':
        return p >= 4 and margin <= 8
    if sport == 'basketball':
        return (p == 4 and secs <= 300 or p > 4) and margin <= 5
    if sport == 'hockey':  # the last 5 minutes of the third, or overtime
        return (p == 3 and secs <= 300 or p > 3) and margin <= 1
    if sport == 'soccer':  # the clock is in minutes, e.g. 78' or 90'+2'
        minute = int((re.match(r'\d+', game['clock'] or '') or [0])[0])
        return p >= 2 and minute >= 75 and margin <= 1
    if sport == 'baseball':
        return p >= 8 and margin <= 2
    return False


SHORT_STAT = {'PASSING YARDS': 'PASS YDS', 'RUSHING YARDS': 'RUSH YDS', 'RECEIVING YARDS': 'REC YDS',
              'RUNS BATTED IN': 'RBI', 'BATTING AVERAGE': 'AVG', 'EARNED RUN AVERAGE': 'ERA',
              'POINTS': 'PTS', 'REBOUNDS': 'REB', 'ASSISTS': 'AST', 'HOME RUNS': 'HR'}
LEADER_ORDER = {'basketball': ['points', 'rebounds', 'assists'],
                'football': ['passingYards', 'rushingYards', 'receivingYards'],
                'hockey': ['goals', 'assists', 'points'], 'soccer': ['goals', 'assists'],
                'baseball': ['hits', 'RBIs', 'homeRuns']}


def top_performers(summary, sport, every=False):
    """Up to three stat categories, each {'label': 'POINTS', 'teams': {abbr: (J.NAME, number)}}, in the sport's
    usual order (points, rebounds, assists; passing, rushing, receiving...). Empty when ESPN has no leaders."""
    by_name = {}
    for team in (summary or {}).get('leaders') or []:
        abbr = team.get('team', {}).get('abbreviation')
        for cat in team.get('leaders') or []:
            if not cat.get('leaders'):
                continue
            shown = cat['leaders'][0].get('displayValue', '')
            yards = re.search(r'(\d+) YDS', shown)
            number = yards.group(1) if yards else shown.split(',')[0].split()[0] if shown else ''
            name = cat['leaders'][0].get('athlete', {}).get('shortName', '').upper().replace('. ', '.')
            label = cat.get('displayName', '').upper()
            entry = by_name.setdefault(cat.get('name'), {'label': SHORT_STAT.get(label, label), 'teams': {}})
            entry['teams'][abbr] = (name, number)
    order = LEADER_ORDER.get(sport, [])
    names = [n for n in order if n in by_name] + [n for n in by_name if n not in order]
    return [by_name[n] for n in (names if every else names[:3])]


def soccer_recap(event, summary):
    """Soccer's recap pages (to do 31): every goal in order, two a page ({'label': 'GOALS', 'rows': [(name, minute,
    abbr)]}), an own goal as 'GUNN OG' under the team it counted for, then each team's top shooter and each keeper's
    saves. From the scoreboard's goal list and ESPN's leaders; passes and interventions are dropped."""
    comp = (event or {}).get('competitions', [{}])[0]
    abbr = {c['team']['id']: c['team']['abbreviation'] for c in comp.get('competitors', [])}
    goals = []
    for d in comp.get('details') or []:
        if not d.get('scoringPlay') or d.get('shootout'):
            continue
        who = (d.get('athletesInvolved') or [{}])[0].get('displayName', '')
        name = alerts.short_name(who).split('.', 1)[-1] or 'GOAL'
        goals.append((name + (' OG' if d.get('ownGoal') else ''), (d.get('clock') or {}).get('displayValue', '').replace("'", ''),
                      abbr.get((d.get('team') or {}).get('id'), '')))
    pages = [{'label': 'GOALS', 'rows': goals[i:i + 2]} for i in range(0, len(goals), 2)]
    stats = {c['label']: c for c in top_performers(summary, 'soccer', every=True)}
    for name, short in (('TOTAL SHOTS', 'SHOTS'), ('SAVES', 'SAVES')):
        if name in stats:
            pages.append(dict(stats[name], label=short))
    return pages


def leaders(raw, sport):
    """The stat pages for the break and final summaries."""
    if sport == 'soccer':
        return soccer_recap(raw.get('event'), raw.get('summary'))
    return top_performers(raw.get('summary'), sport)


def football_situation(sit, left, right):
    """Down, distance, and ball position measured in yards from the left team's goal line (0-100)."""
    poss = {left['id']: 'left', right['id']: 'right'}.get(sit.get('possession'))
    if not poss or not sit.get('down') or not sit.get('possessionText'):  # breaks leave a stale down with no spot
        return {'possession': poss, 'down': None}
    side, _, yards = (sit.get('possessionText') or '50').rpartition(' ')
    yards = int(yards)
    ball = yards if side == left['abbr'] else 100 - yards if side == right['abbr'] else 50
    goal = 'Goal' in (sit.get('shortDownDistanceText') or '')
    return {'possession': poss, 'down': sit['down'], 'distance': sit.get('distance'), 'goal': goal,
            'spot': sit.get('possessionText') or '', 'ball': ball, 'red_zone': bool(sit.get('isRedZone'))}


def baseball_situation(sit, mlb, left, right, top_half):
    batter = ((sit.get('batter') or {}).get('athlete') or {}).get('shortName', '')
    pitcher = ((sit.get('pitcher') or {}).get('athlete') or {}).get('shortName', '')
    out = {'balls': sit.get('balls', 0), 'strikes': sit.get('strikes', 0), 'outs': sit.get('outs', 0),
           'bases': [bool(sit.get('onFirst')), bool(sit.get('onSecond')), bool(sit.get('onThird'))],
           'batter': batter.upper().replace('. ', '.'), 'pitcher': pitcher.upper().replace('. ', '.'),
           'batting': 'left' if (top_half == (not left['home'])) else 'right', 'pitches': [], 'batter_avg': None}
    if mlb:
        events = [e for e in (mlb.get('current') or {}).get('playEvents') or [] if e.get('isPitch')]
        for e in events:
            coords = (e.get('pitchData') or {}).get('coordinates') or {}
            zone = e.get('pitchData') or {}
            if coords.get('pX') is None:
                continue
            out['pitches'].append({'x': coords['pX'], 'z': coords['pZ'], 'top': zone.get('strikeZoneTop', 3.4),
                                   'bottom': zone.get('strikeZoneBottom', 1.6),
                                   'call': (e.get('details') or {}).get('code', ''),
                                   'strike': (e.get('details') or {}).get('isStrike', False),
                                   'type': ((e.get('details') or {}).get('type') or {}).get('code', ''),
                                   'speed': zone.get('startSpeed')})
        out['batter_avg'] = mlb.get('batter_avg')
        # between innings MLB's offense block is already the team coming up: its next three hitters
        off = mlb.get('offense') or {}
        out['due_up'] = [mlb_name(off[k]['fullName']) for k in ('batter', 'onDeck', 'inHole')
                         if (off.get(k) or {}).get('fullName')]
        line = mlb.get('linescore') or {}
        if line.get('teams'):
            sides = {'left': 'home' if left['home'] else 'away', 'right': 'home' if right['home'] else 'away'}
            out['line'] = {s: line['teams'][k] for s, k in sides.items()}
            out['box'] = {s: (mlb.get('box') or {}).get(k, {}) for s, k in sides.items()}
            out['innings'] = [((i.get(sides['left']) or {}).get('runs'), (i.get(sides['right']) or {}).get('runs'))
                              for i in line.get('innings') or []]
    return out


def soccer_situation(comp, left, right):
    """The latest goal: scorer, minute, which side scored."""
    goals = [d for d in comp.get('details') or [] if (d.get('type') or {}).get('text', '').startswith(('Goal', 'Penalty - Scored', 'Own Goal'))]
    if not goals:
        return {'last_goal': None}
    g = goals[-1]
    who = (g.get('athletesInvolved') or [{}])[0]
    name = (who.get('shortName') or who.get('displayName') or '').upper().replace('. ', '.')
    side = 'left' if (g.get('team') or {}).get('id') == left['id'] else 'right'
    return {'last_goal': {'name': name, 'minute': (g.get('clock') or {}).get('displayValue', ''), 'side': side}}


def hockey_situation(nhl, left, right):
    """Which side is on the power play and for how long, from the NHL's situation block."""
    if not nhl:
        return {'power_play': None}
    for side, team in (('left', left), ('right', right)):
        for key in ('awayTeam', 'homeTeam'):
            t = nhl.get(key) or {}
            if t.get('abbrev') == team['abbr'] and 'PP' in (t.get('situationDescriptions') or []):
                return {'power_play': {'side': side, 'time': re.sub(r'^0(?=\d)', '', nhl.get('timeRemaining', ''))}}  # 01:24 -> 1:24, 00:12 -> 0:12
    return {'power_play': None}


def hockey_last_goal(summary, left):
    """The latest goal's scorer and period from ESPN's plays, in the same shape as soccer's last goal."""
    goals = [p for p in (summary or {}).get('plays') or [] if p.get('scoringPlay')]
    if not goals:
        return None
    g = goals[-1]
    who = next((x['athlete'] for x in g.get('participants') or [] if x.get('type') == 'scorer'), {})
    name = (who.get('shortName') or '').upper().replace('. ', '.')
    period = (g.get('period') or {}).get('displayValue', '')
    side = 'left' if (g.get('team') or {}).get('id') == left['id'] else 'right'
    return {'name': name, 'minute': period if period.isalpha() else f'P{period[:1]}', 'side': side}


def hockey_stats(summary, left, right):
    """Shots, power plays (goals/chances) and the rest of the box score per side from ESPN's box score: [(label, left, right)]."""
    teams = {t['team'].get('abbreviation'): {x['name']: x.get('displayValue', '') for x in t.get('statistics', [])}
             for t in ((summary or {}).get('boxscore') or {}).get('teams', [])}
    a, b = teams.get(left['abbr']), teams.get(right['abbr'])
    if not (a and b and a.get('shotsTotal')):
        return []
    pp = lambda t: f"{t.get('powerPlayGoals', 0)}/{t.get('powerPlayOpportunities', 0)}"
    rows = [('SHOTS', a['shotsTotal'], b['shotsTotal']), ('PP', pp(a), pp(b))]
    return rows + [(label, a.get(key, '0'), b.get(key, '0')) for label, key in (
        ('FACEOFFS', 'faceoffsWon'), ('HITS', 'hits'), ('BLOCKS', 'blockedShots'), ('GIVEAWAYS', 'giveaways'),
        ('PIM', 'penaltyMinutes'))]


def soccer_stats(summary, left, right):
    """Possession, shots, on target, corners, fouls, yellows and saves per side from ESPN's box score."""
    teams = {t['team'].get('abbreviation'): {x['name']: x.get('displayValue', '') for x in t.get('statistics', [])}
             for t in ((summary or {}).get('boxscore') or {}).get('teams', [])}
    a, b = teams.get(left['abbr']), teams.get(right['abbr'])
    if not (a and b and a.get('possessionPct')):
        return []
    pct = lambda t: str(round(float(t.get('possessionPct') or 0)))
    return [('POSS', pct(a), pct(b))] + [(label, a.get(key, '0'), b.get(key, '0')) for label, key in (
        ('SHOTS', 'totalShots'), ('ON TARGET', 'shotsOnTarget'), ('CORNERS', 'wonCorners'), ('FOULS', 'foulsCommitted'),
        ('YELLOWS', 'yellowCards'), ('SAVES', 'saves'))]


def parse_game(raw, ours, sport):
    """Everything the slides need. Our team goes on the left; in other teams' games, away is left."""
    today = datetime.now(CENTRAL).date()
    if not raw or not raw.get('event'):
        return {'state': None,
                'in_season': in_season((raw or {}).get('season'), today)}
    e = raw['event']
    comp, status = e['competitions'][0], e['status']
    teams = [{'abbr': c['team']['abbreviation'], 'id': c['id'], 'score': int(c.get('score') or 0),
              'colors': [c['team'].get('color'), c['team'].get('alternateColor')],
              'home': c['homeAway'] == 'home', 'logo': c['team'].get('logo'),
              'name': (c['team'].get('shortDisplayName') or '').upper(),  # VIKINGS; a college's short name
              'record': next((r.get('summary') for r in c.get('records') or [] if r.get('summary')), '')}
             for c in comp['competitors']]
    teams.sort(key=lambda t: (t['abbr'] != ours, t['home']))
    left, right = teams
    notes = [n.get('headline', '') for n in comp.get('notes') or []]
    tv = next((n for b in comp.get('broadcasts') or [] for n in b.get('names') or []), '')
    game = {'id': e['id'], 'sport': sport, 'league': league_of(e), 'start': e.get('date'), 'tv': tv,
            'state': status['type']['state'], 'period': status.get('period') or 0,
            'clock': status.get('displayClock', ''), 'detail': status['type'].get('shortDetail', ''),
            'left': left, 'right': right, 'home_win': None, 'win_current': True,
            'note': event_label(notes[0] if notes else ''), 'series': series_label((comp.get('series') or {}).get('summary')),
            'postseason': (e.get('season') or {}).get('type') == 3 or any('Playoff' in n for n in notes),
            'in_season': in_season(raw.get('season'), today)}
    game['label'] = clock_label(sport, game['period'], game['clock'], game['detail'])
    game['over'] = game['state'] == 'post'  # ESPN's Final is the word; the summary replaces the live slide then
    if sport in SO_ROUNDS:  # a penalty shootout (to do 34): soccer's period 5, hockey's SO
        so = shootout(raw, sport, left, right, game['state'] == 'in' and (
            game['period'] >= 5 if sport == 'soccer' else game['label'] == 'SO'))
        if so:
            game['shootout'] = so
    if game['over']:
        game['final'] = final_label(sport, game['period'], game['detail'])
        game['leaders'] = leaders(raw, sport)
        if game.get('shootout', {}).get('kicks'):
            game['final'] = 'FINAL PENS' if sport == 'soccer' else 'FINAL SO'
            game['leaders'] = (game['leaders'] or []) + [{'label': '', 'shootout': game['shootout']}]  # FINAL PENS says it
    if game['state'] != 'in':
        return game
    # a break in play (halftime, between quarters or periods): the game steps out of the live share after a summary.
    # Baseball keeps its own between-innings view (who's due up, the line score): those breaks are two minutes.
    game['break'] = sport != 'baseball' and bool(re.match(r'(HALF|HT|END|INT)', game['label']))
    game['leaders'] = leaders(raw, sport)  # the break summary, and basketball's live view
    sit = comp.get('situation') or {}
    if sport == 'football':
        if game['detail'].upper().startswith(('HALF', 'END')):
            sit = dict(sit, down=None, possession=None)  # no down, distance or possession during breaks
        game['home_win'] = ((sit.get('lastPlay') or {}).get('probability') or {}).get('homeWinPercentage')
        game.update(football_situation(sit, left, right))
    elif sport == 'baseball':
        game['home_win'] = ((sit.get('lastPlay') or {}).get('probability') or {}).get('homeWinPercentage')
        if game['home_win'] is None:  # the scoreboard only sometimes has it (46 of ~1000 polls one night); the
            game['home_win'] = latest_win_prob(raw.get('summary'))  # summary keeps one per play
        game.update(baseball_situation(sit, raw.get('mlb'), left, right, game['detail'].upper().startswith('TOP')))
    elif sport == 'soccer':
        game.update(soccer_situation(comp, left, right))
        game['stats'] = soccer_stats(raw.get('summary'), left, right)
    elif sport == 'hockey':
        game.update(hockey_situation(raw.get('nhl'), left, right))
        game['stats'] = hockey_stats(raw.get('summary'), left, right)
        game['last_goal'] = hockey_last_goal(raw.get('summary'), left)
    elif raw.get('summary'):
        home, away = (left, right) if left['home'] else (right, left)
        win = current_win_prob(raw['summary'], game['period'], game['clock'], home['score'], away['score'])
        if win:
            game['home_win'], game['win_current'] = win
    return game


# ---------- Feeds ----------

def recording_path(folder, event):
    day = datetime.fromisoformat(event['date'].replace('Z', '+00:00')).astimezone(CENTRAL).date()
    return recorder.RECORDINGS / folder / f"{day}-{event['shortName'].replace(' ', '').replace('@', '-at-')}.jsonl.gz"


def _plays(abbr):
    return lambda e: abbr in (c['team']['abbreviation'] for c in e['competitions'][0]['competitors'])


DOWN_KEEP_SECONDS = 240  # how long the last down and field strip stay up while ESPN sends none
NEW_DRIVE = ('INTERCEPT', 'FUMBLE', 'PUNT', 'KICK', 'TOUCHDOWN', 'FIELD GOAL', 'SAFETY', 'TURNOVER', 'ON DOWNS')


def keep_down(prev, game, last_play, now):
    """ESPN leaves the down out after a score, on kickoffs, timeouts, reviews and TV breaks, and the football slide went
    half blank (to do 82). Carry the last down, distance and field strip over for a few minutes, marked `down_stale` so
    the slide draws them dim. They are dropped when the score or the team with the ball changes, when the last play
    ended a drive (turnover, punt, kick, score), and when a break starts, since then the down belongs to a drive that
    is over."""
    if game.get('sport') != 'football' or game.get('state') != 'in' or game.get('break'):
        return
    if game.get('down'):
        game['down_at'] = now  # when a real down was last seen
        return
    if not prev or prev.get('id') != game.get('id') or not prev.get('down'):
        return
    same_score = all(prev[s]['score'] == game[s]['score'] for s in ('left', 'right'))
    same_ball = game.get('possession') in (None, prev.get('possession'))
    text = ' '.join(str(x) for x in ((last_play or {}).get('text'), ((last_play or {}).get('type') or {}).get('text'))).upper()
    if same_score and same_ball and not any(w in text for w in NEW_DRIVE) and now - prev['down_at'] < DOWN_KEEP_SECONDS:
        for k in ('down', 'distance', 'goal', 'spot', 'ball', 'red_zone', 'down_at'):
            game[k] = prev[k]
        game['possession'] = prev.get('possession')
        game['down_stale'] = True


class GameFeed(Feed):
    """One game today (a team's, or a league's championship). Every poll while it's live, and the first one
    after, is recorded for replay."""

    def __init__(self, name, league, sport, ours=None, pick=None, query=''):
        self.league, self.sport, self.ours, self.query = league, sport, ours, query
        self.pick = pick or _plays(ours)
        self.folder = league.split('/')[-1]
        self._last_state = None
        self._prev, self._memory = None, {'ours': bool(ours)}  # alert detection: last poll and what already fired
        self.alerts = []  # new alerts; the engine takes them
        self._ended = {}  # game id -> when we first saw it over (ESPN gives no end time)
        self._breaks = {}  # (game id, break label) -> when we first saw that break
        super().__init__(name, self._poll, lambda g: 15 if g and g['state'] == 'in' else
                         300 if g and (g.get('over') or g['state'] is None) else 60, stale_after=900)

    def _poll(self):
        raw = fetch_game_raw(self.league, self.pick, self.query)
        state = raw['event'] and raw['event']['status']['type']['state']
        if state == 'in' or self._last_state == 'in':
            recorder.append(recording_path(self.folder, raw['event']), raw)
        self._last_state = state
        return self.parse(raw)

    def parse(self, raw):
        game = parse_game(raw, self.ours, self.sport)
        prev = self._prev
        keep_down(prev, game, (((raw.get('event') or {}).get('competitions') or [{}])[0].get('situation') or {}).get('lastPlay'),
                  time.time())
        try:
            found = alerts.detect(self._prev, game, raw, self._memory)
            for a in found:
                a['mn'] = bool(self.ours)  # a Minnesota team's game, not just a championship
            self.alerts += found
        except Exception:
            log.exception('alert detection failed for %s', self.name)
        self._prev = game
        if game.get('break'):
            game['break_since'] = self._breaks.setdefault((game['id'], game['label']), time.time())
        if game.get('over'):
            if game['id'] not in self._ended:
                self._ended[game['id']] = time.time() if (prev or {}).get('state') == 'in' else estimated_end(game)
            game['ended_at'] = self._ended[game['id']]
            if game['leaders']:
                self._ended[game['id'], 'leaders'] = game['leaders']
            game['leaders'] = game['leaders'] or self._ended.get((game['id'], 'leaders'))  # keep them if ESPN drops them
        return game


GAME_HOURS = {'football': 3.25, 'basketball': 2.25, 'hockey': 2.5, 'baseball': 3, 'soccer': 1.9}


def estimated_end(game):
    """A game that was already over when we first saw it (after a restart, say) ended about a game's length after
    it started, not now: otherwise every restart would make an old final look brand new."""
    try:
        start = datetime.fromisoformat(game['start'].replace('Z', '+00:00')).timestamp()
    except (AttributeError, KeyError, ValueError):
        return time.time() - FINAL_UNKNOWN_AGE
    return min(time.time(), start + GAME_HOURS.get(game['sport'], 3) * 3600)


FINAL_UNKNOWN_AGE = 3600  # no start time: treat it as an hour old, past the just-ended takeover


class FantasyGames(Feed):
    """Every live NFL game with one of Matt's fantasy starters in it (except the Vikings', which has its own feed),
    watched play by play, so his players' touchdowns and big plays anywhere get their animation. The plays come from
    ESPN's play-by-play, not guessed from points; the engine keeps only the ones that are his."""

    def __init__(self, fantasy):
        self.fantasy = fantasy
        self.alerts, self._prev, self._memory = [], {}, {}
        super().__init__('Fantasy NFL games (ESPN)', self._poll,
                         lambda d: 30 if (self.fantasy.data or {}).get('nfl_live') else 600, stale_after=3600)

    def _poll(self):
        data = self.fantasy.data or {}
        mine = {p['team'] for lg in data.get('leagues', []) if lg.get('mine')
                for p in lg['mine'][0].get('starters') or [] if p.get('team')}
        ours = {t.abbr for t in TEAMS if t.league == 'football/nfl'}
        if not data.get('nfl_live') or not mine:
            return {'watching': 0}
        watching = 0
        for e in _get(f'{ESPN}/football/nfl/scoreboard').get('events', []):
            abbrs = {c['team']['abbreviation'] for c in e['competitions'][0]['competitors']}
            state = e['status']['type']['state']
            was_live = (self._prev.get(e['id']) or {}).get('state') == 'in'  # one more look after the final whistle
            if not abbrs & mine or abbrs & ours or not (state == 'in' or state == 'post' and was_live):
                continue
            raw = {'event': e, 'summary': recorder.trim_summary(_get(f"{ESPN}/football/nfl/summary?event={e['id']}"))}
            game = parse_game(raw, '', 'football')
            found = alerts.detect(self._prev.get(e['id']), game, raw, self._memory.setdefault(e['id'], {}))
            self.alerts += [dict(a, fantasy_only=True) for a in found]
            self._prev[e['id']] = game
            watching += 1
        return {'watching': watching}


def championship_pick(pattern, exclude):
    """Today's championship game in a league, unless a followed team plays in it (its own feed covers it).
    pattern: a regex, or a function returning one. exclude: every followed team's abbreviation in the league."""
    def pick(e):
        rx = re.compile(pattern() if callable(pattern) else pattern)  # college patterns are looked up from ESPN
        return (any(rx.search(n.get('headline', '')) for n in e['competitions'][0].get('notes') or [])
                and not set(exclude) & {c['team']['abbreviation'] for c in e['competitions'][0]['competitors']})
    return pick


def _plays_first(team):
    """This team's game, unless a team listed before it in the same league plays in it: Vikings-Packers is the
    Vikings feed's, so the game (and its alerts) only shows once."""
    earlier = {t.abbr for t in TEAMS[:TEAMS.index(team)] if t.league == team.league}
    return lambda e: _plays(team.abbr)(e) and not any(_plays(a)(e) for a in earlier)


def game_feeds():
    feeds = {t.key: GameFeed(f'{t.name} (ESPN)', t.league, t.sport, ours=t.abbr, pick=_plays_first(t), query=t.query)
             for t in TEAMS}
    ours = {}  # every followed team in each league: the Vikings and the Packers both keep the Super Bowl feed off their game
    for t in TEAMS:
        ours.setdefault(t.league, set()).add(t.abbr)
    for key, league, sport, pattern, query in CHAMPIONSHIPS:
        label = re.sub(r'(CONF|TITLE)$', lambda m: ' conference' if m[1] == 'CONF' else ' title', key.upper())
        feeds[f'champ_{key}'] = GameFeed(f'{label} final (ESPN)', league, sport,
                                         pick=championship_pick(pattern, ours.get(league, ())), query=query)
    return feeds


# ---------- Team info: record, standings, results, schedule (dashboards, digests, calendar) ----------

def ordinal(n):
    return f"{n}{'TH' if 10 <= n % 100 <= 20 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')}"


def rank_label(values, mine):
    """Place among values where lower is better, shared when tied: '2ND', or 'T2ND' when someone else has the same."""
    return ('T' if values.count(mine) > 1 else '') + ordinal(1 + sum(v < mine for v in values))


def _groups(node, path=()):
    """(path of (name, abbreviation) per level, entries) for every standings group."""
    name = re.sub(r' (Division|Conference)$', '', node.get('name') or '')
    level = (name, node.get('abbreviation') or name)
    if node.get('standings'):
        yield path + (level,), node['standings'].get('entries', [])
    for child in node.get('children') or []:
        yield from _groups(child, path + (level,))


def _short(level):
    name, abbr = level
    name = name.replace('American League', 'AL').replace('National League', 'NL')
    return (name if len(name) <= 13 else abbr).upper()


def standings_lines(league, abbr):
    """['1ST NFC NORTH', '1ST IN NFL']: division (or conference) place, then place in the league.
    ESPN's entries aren't in order, so rank by points (hockey, soccer) or win percentage."""
    board = _get(f'https://site.api.espn.com/apis/v2/sports/{league}/standings?level=3')
    groups = list(_groups(board))
    mine = next(((p, es) for p, es in groups if any(e['team']['abbreviation'] == abbr for e in es)), None)
    if not mine:
        return []

    def rank(entries):  # level on points (hockey, soccer) or win percentage counts as tied: 'T2ND'
        def key(e):
            st = {x['name']: x.get('value') or 0 for x in e['stats']}
            return -(st.get('points') if league.startswith(('hockey', 'soccer')) else st.get('winPercent', 0))
        me = next(e for e in entries if e['team']['abbreviation'] == abbr)
        return rank_label([key(e) for e in entries], key(me))

    path, entries = mine
    every = [e for _, es in groups for e in es]
    # division (or conference) place, then place in the whole league: '1ST CENTRAL', '3RD IN NHL'
    return [f'{rank(entries)} {_short(path[-1])}', f'{rank(every)} IN {path[0][1].upper()}']


def _game_row(e, team_id):
    comp = e['competitions'][0]
    us = next(c for c in comp['competitors'] if c['team']['id'] == team_id)
    them = next(c for c in comp['competitors'] if c['team']['id'] != team_id)
    score = lambda c: int(float((c.get('score') or {}).get('value', 0))) if isinstance(c.get('score'), dict) else int(c.get('score') or 0)
    tv = next((b.get('media', {}).get('shortName') for b in comp.get('broadcasts') or []
               if b.get('media', {}).get('shortName')), '')
    return {'id': e.get('id'), 'date': e['date'], 'opp': them['team']['abbreviation'], 'home': us['homeAway'] == 'home',
            'us': score(us), 'them': score(them), 'won': us.get('winner'), 'tie': score(us) == score(them), 'tv': tv,
            'logo': us['team'].get('logos', [{}])[0].get('href') if us['team'].get('logos') else None}


LEADER_SKIP = {'Kickoff Yards', 'Punt Yards', 'Interception Yards', 'Personal fouls per game', 'Minutes Per Game',
               'Turnovers Per Game', 'Penalty Minutes', 'Rating', 'MLB Rating', 'Average Game Score'}
LEADER_LABEL = {'Passing Yards': 'PASS YDS', 'Rushing Yards': 'RUSH YDS', 'Receiving Yards': 'REC YDS',
                'Passing Touchdowns': 'PASS TD', 'Rushing Touchdowns': 'RUSH TD', 'Receiving Touchdowns': 'REC TD',
                'Total Tackles': 'TACKLES', 'Total Touchdowns': 'TOTAL TD', 'Total Points': 'POINTS',
                'Sacks': 'SACKS', 'Interceptions': 'INTS', 'Goals': 'GOALS', 'Assists': 'ASSISTS', 'Wins': 'WINS',
                'Shutouts': 'SHUTOUTS', 'Home Runs': 'HR', 'Stolen Bases': 'STEALS'}


def _last_name(name):
    name = unicodedata.normalize('NFKD', name or '').encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+(JR|SR|II|III|IV)\.?$', '', name)


def _top5(label, rows, abbr, lower_better=False):
    """Our team's players in the top 5 of rows [(team abbr, last name, value)]: [(name, 'T4TH IN GOALS')]."""
    values = [v if lower_better else -v for _, _, v in rows]
    return [(_last_name(name), f'{spot} IN {label}') for (team, name, _), v in zip(rows, values)
            if team == abbr and int((spot := rank_label(values, v)).lstrip('T')[:-2]) <= 5]


# NBA and WNBA leaders from NBA.com's own list, which holds only the players who qualify (to do 25)
NBA_LEADERS = 'https://stats.nba.com/stats/leagueLeaders'
NBA_HEADERS = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) '
               'Chrome/126 Safari/537.36', 'Referer': 'https://www.nba.com/', 'Origin': 'https://www.nba.com'}
NBA_STATS = {'PTS': 'PTS', 'REB': 'REB', 'AST': 'AST', 'STL': 'STL', 'BLK': 'BLK', 'FG3M': '3PM'}
# NBA.com won't serve its percentage lists, so they're ranked from the same qualified players, keeping those with the
# NBA's minimum makes (over 82 games) for the games so far
NBA_PCT = {'FG_PCT': ('FG%', 'FGM', 300), 'FG3_PCT': ('3P%', 'FG3M', 82), 'FT_PCT': ('FT%', 'FTM', 125)}


def nba_leader_flags(rows, abbr, percentages=True):
    """rows: NBA.com's leader list as dicts, one a qualified player, per-game numbers."""
    pick = lambda col, rs: [(r['TEAM'], r['PLAYER'].split(' ', 1)[-1], r[col]) for r in rs]
    flags = [f for col, label in NBA_STATS.items() for f in _top5(label, pick(col, rows), abbr)]
    if percentages and rows:  # the WNBA's minimums aren't known here, so it gets no percentage lines
        so_far = max(r['GP'] for r in rows)
        for col, (label, made, season_min) in NBA_PCT.items():
            ok = [r for r in rows if r[made] * r['GP'] >= season_min * so_far / 82]
            flags += _top5(label, pick(col, ok), abbr)
    return flags


def nba_flags(t, now=None):
    now = now or datetime.now(CENTRAL)
    wnba = t.league.endswith('wnba')
    year = now.year - (now.month < (5 if wnba else 10))  # the season that's on, or the last one
    r = requests.get(NBA_LEADERS, headers=NBA_HEADERS, timeout=20, params={
        'LeagueID': '10' if wnba else '00', 'PerMode': 'PerGame', 'Scope': 'S', 'SeasonType': 'Regular Season',
        'Season': str(year) if wnba else f'{year}-{(year + 1) % 100:02d}', 'StatCategory': 'PTS'})
    r.raise_for_status()  # NBA.com sometimes refuses: then no leader lines, not ESPN's unqualified ones
    rs = r.json()['resultSet']
    return nba_leader_flags([dict(zip(rs['headers'], x)) for x in rs['rowSet']], t.abbr, not wnba)


# NHL leaders from the NHL's own lists; its goalie lists already apply the league's minimum games
NHL = 'https://api-web.nhle.com/v1'
NHL_SKATERS = {'goals': 'GOALS', 'assists': 'ASSISTS', 'points': 'PTS'}
NHL_GOALIES = {'wins': 'WINS', 'shutouts': 'SHUTOUTS', 'savePctg': 'SV%', 'goalsAgainstAverage': 'GAA'}


def nhl_leader_flags(skaters, goalies, abbr):
    flags = []
    for data, cats in ((skaters, NHL_SKATERS), (goalies, NHL_GOALIES)):
        for cat, label in cats.items():
            rows = [(x['teamAbbrev'], x['lastName']['default'], x['value']) for x in data.get(cat) or []]
            flags += _top5(label, rows, abbr, lower_better=cat == 'goalsAgainstAverage')
    return flags


def nhl_flags(t):
    return nhl_leader_flags(_get(f"{NHL}/skater-stats-leaders/current?categories={','.join(NHL_SKATERS)}&limit=10"),
                            _get(f"{NHL}/goalie-stats-leaders/current?categories={','.join(NHL_GOALIES)}&limit=10"), t.abbr)


def top5_flags(t):
    """The team's players in their league's top 5 of a stat: [('KAPRIZOV', '1ST IN GOALS')], or 'T4TH' when level
    with someone (the list asks for 10 so a tie at 5th shows). ESPN has no MLS list. The NBA, WNBA and NHL come
    from the leagues' own lists, which leave out players who don't qualify yet (to do 25)."""
    if t.league.endswith(('/nba', '/wnba')):
        return nba_flags(t)
    if t.league.endswith('/nhl'):
        return nhl_flags(t)
    group = '&group=81' if 'college' in t.league else ''  # NDSU: FCS leaders, not FBS
    cats = (_get(f'{ESPN_V3}/{t.league}/leaders?limit=10{group}').get('leaders') or {}).get('categories') or []
    flags, seen = [], set()
    for c in cats:
        label = LEADER_LABEL.get(c.get('displayName'), c.get('abbreviation', ''))
        if c.get('displayName') in LEADER_SKIP or label in seen:  # NBA lists PTS twice (per game, then total)
            continue
        seen.add(label)
        values = [x.get('value') or 0 for x in c.get('leaders', [])]
        if values and values[0] > values[-1]:
            values = [-v for v in values]  # ESPN lists best first; GAA counts up, goals count down
        for x, v in zip(c.get('leaders', []), values):
            spot = rank_label(values, v)
            if str((x.get('team') or {}).get('id')) == str(t.espn_id) and int(spot.lstrip('T')[:-2]) <= 5:
                flags.append((_last_name(x['athlete'].get('lastName')), f'{spot} IN {label}'))
    return flags


def fetch_team_info(t):
    team = _get(f'{ESPN}/{t.league}/teams/{t.espn_id}')['team']
    events = _get(f'{ESPN}/{t.league}/teams/{t.espn_id}/schedule').get('events', [])
    if not any(e['competitions'][0]['status']['type']['completed'] for e in events):  # e.g. a postseason they missed
        events += _get(f'{ESPN}/{t.league}/teams/{t.espn_id}/schedule?seasontype=2').get('events', [])
    done = sorted((e for e in events if e['competitions'][0]['status']['type']['completed']), key=lambda e: e['date'])
    todo = sorted((e for e in events if not e['competitions'][0]['status']['type']['completed']), key=lambda e: e['date'])
    if not todo:
        todo = team.get('nextEvent') or []  # e.g. playoff games not on the regular-season schedule
    try:
        standing = standings_lines(t.league, t.abbr) if 'college' not in t.league else []
    except Exception:
        standing = []
    if not standing and team.get('standingSummary'):  # e.g. '4th in Mountain West' -> '4TH IN MW'
        place, _, conf = team['standingSummary'].upper().partition(' IN ')
        standing = [f"{place} IN {conf if len(conf) <= 10 else ''.join(w[0] for w in conf.split())}" if conf else place]
    logo = next((l['href'] for l in team.get('logos') or [] if l.get('href')), None)
    try:
        flags = top5_flags(t)
    except Exception as e:
        log.warning('leaders for %s failed: %s', t.key, e)
        flags = []
    return {'record': (team.get('record', {}).get('items') or [{}])[0].get('summary', ''), 'standing': standing,
            'results': [_game_row(e, team['id']) for e in done[-3:]][::-1],
            'upcoming': [_game_row(e, team['id']) for e in todo[:4]],
            'color': [team.get('color'), team.get('alternateColor')], 'logo': logo, 'abbr': team.get('abbreviation'),
            'flags': flags}


def team_active(info, now, days=10):
    """Whether the team itself is in season: it played in the last `days` days or plays in the next `days`.
    (A team whose season is over, like the Twins in October, drops out even while its league plays on.)"""
    if not info:
        return False
    dates = [r['date'] for r in info.get('results', [])[:1]] + [u['date'] for u in info.get('upcoming', [])[:1]]
    return any(abs(datetime.fromisoformat(d.replace('Z', '+00:00')) - now) <= timedelta(days=days) for d in dates)


INFO_REFRESH_AFTER = (0, 600)  # seconds after a final: the team's record, now and again once ESPN has caught up


def info_refresh_due(game, done, now):
    """True once at each mark after this game went final, so the team's schedule feed (record, results, upcoming)
    fetches again soon instead of up to 3 hours later (to do 55). `done` remembers the marks already used; a final
    that is old (a restart long after the game) uses them up without asking, since start-up fetches anyway."""
    if not (game and game.get('over') and game.get('ended_at') and game.get('id')):
        return False
    age, due = now - game['ended_at'], False
    for mark in INFO_REFRESH_AFTER:
        if (game['id'], mark) not in done and age >= mark:
            done.add((game['id'], mark))
            due = due or age < mark + 1800
    return due


def info_feeds():
    return {f'info_{t.key}': Feed(f'{t.name} schedule (ESPN)', lambda t=t: fetch_team_info(t), 3 * 3600,
                                  stale_after=12 * 3600) for t in TEAMS}


# ---------- Test-mode samples ----------

def _team(abbr, score, colors, home, tid, league):
    logo = (f'https://a.espncdn.com/i/teamlogos/soccer/500/{tid}.png' if league == 'mls' else
            f'https://a.espncdn.com/i/teamlogos/{league}/500/scoreboard/{abbr.lower()}.png')
    return {'abbr': abbr, 'id': tid, 'score': score, 'colors': colors, 'home': home, 'record': '', 'logo': logo}


def _sample(sport, league, label, left, right, **extra):
    return {'id': 'sample', 'sport': sport, 'league': league, 'state': 'in', 'period': 3, 'clock': '4:12',
            'detail': '', 'label': label, 'home_win': None, 'win_current': True, 'over': False,
            'postseason': False, 'in_season': True, 'note': '', 'series': '', 'left': left, 'right': right, **extra}


SAMPLE_GAMES = {
    'wolves': _sample('basketball', 'nba', 'Q3 4:12', _team('MIN', 91, ['266092', '79bc43'], False, '16', 'nba'),
                      _team('CLE', 87, ['860038', 'bc945c'], True, '5', 'nba'), home_win=0.38,
                      leaders=[{'label': 'PTS', 'teams': {'MIN': ('A.EDWARDS', '28'), 'CLE': ('D.MITCHELL', '24')}},
                               {'label': 'REB', 'teams': {'MIN': ('R.GOBERT', '11'), 'CLE': ('E.MOBLEY', '9')}}]),
    'vikings': _sample('football', 'nfl', 'Q3 4:12', _team('MIN', 21, ['4f2683', 'ffc62f'], False, '16', 'nfl'),
                       _team('GB', 17, ['204e32', 'ffb612'], True, '9', 'nfl'), home_win=0.41, possession='left', down=2, distance=7,
                       goal=False, spot='GB 34', ball=66, red_zone=False),
    'wild': _sample('hockey', 'nhl', 'P3 8:51', _team('MIN', 3, ['154734', 'a6192e'], False, '30', 'nhl'),
                    _team('UTA', 2, ['71afe5', '090909'], True, '129764', 'nhl'),
                    power_play={'side': 'left', 'time': '1:23'},
                    last_goal={'name': 'K.KAPRIZOV', 'minute': 'P3', 'side': 'left'},
                    stats=[('SHOTS', '27', '19'), ('PP', '1/3', '0/2'), ('FACEOFFS', '28', '22'),
                           ('HITS', '18', '15'), ('BLOCKS', '12', '19'), ('GIVEAWAYS', '13', '15'), ('PIM', '4', '6')]),
    'mnufc': _sample('soccer', 'mls', "81'", _team('MIN', 2, ['585958', '9bcee3'], True, '17362', 'mls'),
                     _team('SEA', 1, ['2dc84d', '0033a0'], False, '9726', 'mls'),
                     last_goal={'name': 'K.ROSALES', 'minute': "61'", 'side': 'left'}, period=2, clock="81'"),
    'twins': _sample('baseball', 'mlb', 'BOT 7', _team('MIN', 4, ['031f40', 'e20e32'], True, '9', 'mlb'),
                     _team('CLE', 3, ['002b5c', 'e31937'], False, '5', 'mlb'), home_win=0.64, balls=2, strikes=2,
                     outs=1, bases=[True, False, True], batter='B.BUXTON', pitcher='E.CLASE', batting='left',
                     batter_avg='.284', due_up=['B.BUXTON', 'B.LEE', 'R.LEWIS'],
                     line={'left': {'runs': 4, 'hits': 8, 'errors': 0, 'leftOnBase': 6},
                           'right': {'runs': 3, 'hits': 6, 'errors': 1, 'leftOnBase': 4}},
                     innings=[(0, 1), (2, 0), (0, 0), (0, 2), (1, 0), (0, 0), (1, None)],
                     box={'left': {'pitcher': ('J.DURAN', '1.0IP 2K 0ER'), 'hitter': ('B.BUXTON', '2-3 HR 2RBI')},
                          'right': {'pitcher': ('E.CLASE', '0.2IP 1K 1ER'), 'hitter': ('J.RAMIREZ', '1-3')}},
                     pitches=[
                         {'x': -0.6, 'z': 2.1, 'top': 3.4, 'bottom': 1.6, 'call': 'B', 'strike': False, 'type': 'SL', 'speed': 88.1},
                         {'x': 0.2, 'z': 2.6, 'top': 3.4, 'bottom': 1.6, 'call': 'C', 'strike': True, 'type': 'FC', 'speed': 99.4},
                         {'x': 1.1, 'z': 3.9, 'top': 3.4, 'bottom': 1.6, 'call': 'B', 'strike': False, 'type': 'FC', 'speed': 100.2},
                         {'x': -0.2, 'z': 1.9, 'top': 3.4, 'bottom': 1.6, 'call': 'F', 'strike': True, 'type': 'SL', 'speed': 89.0}]),
    'champ_mlb': _sample('baseball', 'mlb', 'TOP 9', _team('LAD', 5, ['005a9c', 'ef3e42'], False, '19', 'mlb'),
                         _team('TOR', 4, ['134a8e', 'e8291c'], True, '14', 'mlb'), note='WORLD SERIES G7',
                         series='SERIES TIED 3-3', balls=1, strikes=2, outs=2, bases=[False, True, False]),
}


def _info(abbr, league, colors, record, standing, results, upcoming, tid=''):
    row = lambda date, opp, home, us=0, them=0, tv='': {'date': date, 'opp': opp, 'home': home, 'us': us, 'them': them,
                                                       'won': us > them, 'tie': us == them and us > 0, 'tv': tv}
    logo = (f'https://a.espncdn.com/i/teamlogos/soccer/500/{tid}.png' if league == 'mls' else
            f'https://a.espncdn.com/i/teamlogos/{league}/500/{abbr.lower()}.png')
    return {'record': record, 'standing': standing, 'abbr': abbr, 'color': colors, 'logo': logo,
            'results': [row(*r) for r in results], 'upcoming': [row(*u) for u in upcoming]}


SAMPLE_INFO = {
    'vikings': _info('MIN', 'nfl', ['4f2683', 'ffc62f'], '6-0', ['1ST NFC NORTH', '1ST IN NFL'],
                     [('2026-10-25T17:00Z', 'IND', True, 16, 10)],
                     [('2026-11-01T18:00Z', 'DET', False, 0, 0, 'FOX'), ('2026-11-10T01:15Z', 'BUF', True, 0, 0, 'ESPN')]),
    'wild': _info('MIN', 'nhl', ['154734', 'a6192e'], '8-3-2', ['1ST CENTRAL', '3RD IN NHL'],
                  [('2026-10-26T02:00Z', 'VAN', False, 4, 2), ('2026-10-24T02:00Z', 'SEA', False, 5, 1),
                   ('2026-10-22T00:00Z', 'CGY', True, 1, 2)],
                  [('2026-10-28T01:00Z', 'UTA', False, 0, 0, 'ESPN+')]),
    'mnufc': _info('MIN', 'mls', ['585958', '9bcee3'], '8-11-12', ['12TH WESTERN', '24TH IN MLS'],
                   [('2026-10-19T00:00Z', 'HOU', True, 0, 0), ('2026-10-12T00:00Z', 'STL', False, 3, 2)],
                   [('2026-10-29T00:30Z', 'SKC', True, 0, 0, 'APPLE TV')], tid='17362'),
}
SAMPLE_INFO['wild']['flags'] = [('KAPRIZOV', '1ST IN GOALS'), ('KAPRIZOV', 'T3RD IN PTS')]
