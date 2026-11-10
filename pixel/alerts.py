"""Alerts: what just happened in a live game, worked out by comparing each poll of ESPN with the one before.
Every alert is something the data confirms; when a detail is missing the alert falls back to a plain version
(a missed field goal with no reason listed is just "NO GOOD")."""
import re
import time
import unicodedata
from datetime import datetime


ORD = {1: '1ST', 2: '2ND', 3: '3RD', 4: '4TH'}


def _side(game, team_id):
    """(scoring side, other side) for an ESPN team id; left when unknown."""
    if str(team_id) == str(game['right']['id']):
        return game['right'], game['left']
    return game['left'], game['right']


def short_name(name):
    """How names show on the board (to do 30): 'Nectarios Triantis' -> 'N.TRIANTIS', 'S. Barkley' -> 'S.BARKLEY',
    accents off ('Tomás' drew as 'TOM S': the small font has no accented letters)."""
    name = ''.join(c for c in unicodedata.normalize('NFKD', name or '') if not unicodedata.combining(c))
    name = re.sub(r'\b([A-Z])\.\s+', r'\1.', name.upper().strip())
    if '.' not in name and ' ' in name:
        first, rest = name.split(' ', 1)
        name = f'{first[0]}.{rest}'
    return name


def _alert(kind, game, team, label, sub='', **extra):
    if extra.get('player'):
        extra['player'] = short_name(extra['player'])
    side, other = _side(game, team) if not isinstance(team, dict) else (team, game['right'] if team is game['left'] else game['left'])
    return {'kind': kind, 'sport': game['sport'], 'label': label, 'sub': sub, 'game_id': game['id'],
            'league': game.get('league', 'team'),
            'team': {k: side.get(k) for k in ('abbr', 'colors', 'score', 'logo')},
            'other': {k: other[k] for k in ('abbr', 'colors', 'score')},
            'left': {k: game['left'].get(k) for k in ('abbr', 'colors', 'score', 'home', 'name')},
            'right': {k: game['right'].get(k) for k in ('abbr', 'colors', 'score', 'home', 'name')}, **extra}


def fantasy_flip(league, me_nick, opp_nick, before, after):
    """Matt's projected winner changed in a fantasy matchup: his win chance crossed 50% one way or the other."""
    ahead = after > 0.5  # it's the odds crossing 50%, not a real lead change (to do 40)
    me = {'abbr': me_nick, 'colors': ['2fd3b0', '2fd3b0'], 'score': round(after * 100)}
    opp = {'abbr': opp_nick, 'colors': ['ff7a59', 'ff7a59'], 'score': round((1 - after) * 100)}
    return {'kind': 'fantasy_flip', 'sport': 'football', 'label': 'FAVORED!' if ahead else 'UNDERDOG', 'sub': league,
            'game_id': f'fantasy {league}', 'team': me, 'other': opp, 'left': me, 'right': opp,
            'before': before, 'after': after, 'fantasy': 'mine', 'mn': True}


def _name(text):
    """The player at the start of a play's text: 'S.Barkley right end...' -> 'S.BARKLEY'."""
    text = re.sub(r'^\(.*?\)\s*', '', (text or '').strip())
    text = re.sub(r'^\(.*?\)\s*', '', text)
    m = re.match(r"([A-Z][\w.'-]*(?:\s[A-Z][\w'-]+)?)", text)
    return m[1].upper() if m else ''


# ---------- Football ----------

def _fg_reason(text):
    t = text.upper()
    for key, reason in (('WIDE RIGHT', 'WIDE RIGHT'), ('WIDE LEFT', 'WIDE LEFT'), ('SHORT', 'SHORT'),
                        ('CROSSBAR', 'HIT CROSSBAR'), ('UPRIGHT', 'HIT UPRIGHT')):
        if key in t:
            return reason
    return ''


def point_after(p, game, team):
    """The try after a touchdown, once ESPN has added it to the play's text."""
    up = (p.get('text') or '').upper()
    if 'TWO-POINT' in up and ('SUCCEEDS' in up or 'ATTEMPT IS GOOD' in up):
        return [_alert('two_point', game, team, '2-PT GOOD')]
    if 'TWO-POINT' in up and any(w in up for w in ('FAILS', 'FAILED', 'NO GOOD')):  # to do 38
        return [_alert('two_point_fail', game, team, 'NO GOOD')]
    if 'EXTRA POINT IS GOOD' in up:
        return [_alert('extra_point', game, team, 'EXTRA POINT')]
    return []


def football(p, game, scorer):
    """One play -> alerts. scorer: ESPN team id whose score went up on this play, if any."""
    kind, text, yards = p['type']['text'], p.get('text') or '', p.get('statYardage') or 0
    offense = ((p.get('start') or {}).get('team') or {}).get('id')
    up = text.upper()
    out = []
    if 'Touchdown' in kind:
        team = scorer or offense
        if 'Rushing' in kind:
            out.append(_alert('td_rush', game, team, 'TOUCHDOWN', f'{yards} YD RUN', player=_name(text), yards=yards))
        elif 'Passing' in kind:
            catch = re.search(r' to ([A-Z][\w.\'-]+)', text)
            out.append(_alert('td_pass', game, team, 'TOUCHDOWN', f'{yards} YD PASS', yards=yards,
                              player=catch[1].upper() if catch else _name(text)))
        elif 'Kickoff' in kind or 'Punt' in kind:
            out.append(_alert('td_return', game, team, 'TOUCHDOWN', f"{yards} YD RETURN",
                              player=_name(re.sub(r'^.*?(kicks|punts).*?,\s*', '', text)), yards=yards))
        else:  # interception, fumble or blocked-kick return
            what = 'PICK SIX' if 'Interception' in kind else 'FUMBLE RETURN' if 'Fumble' in kind else 'RETURN TD'
            out.append(_alert('td_defense', game, team, 'TOUCHDOWN', what, yards=yards))
        out += point_after(p, game, team)
    elif kind == 'Field Goal Good':
        out.append(_alert('fg_good', game, offense, 'GOOD!', f'{yards} YD FIELD GOAL', yards=yards))
    elif 'Blocked' in kind:
        out.append(_alert('blocked', game, offense, 'BLOCKED!', kind.upper().replace('BLOCKED ', '')))
    elif 'Field Goal' in kind and ('Missed' in kind or 'NO GOOD' in up):
        reason = _fg_reason(text)
        out.append(_alert('fg_miss', game, offense, 'NO GOOD', reason, reason=reason, yards=yards))
    elif 'Safety' in kind or ' SAFETY' in up:
        out.append(_alert('safety', game, scorer or offense, 'SAFETY', '+2'))
    elif p.get('isTurnover') or kind in ('Interception', 'Pass Interception Return', 'Fumble Recovery (Opponent)'):
        defense = game['right']['id'] if str(offense) == str(game['left']['id']) else game['left']['id']
        by = re.search(r'(?:INTERCEPTED|RECOVERED) by ([A-Z][\w.\'-]+)', text, re.I)
        if 'Interception' in kind or 'INTERCEPTED' in up:
            out.append(_alert('big_play', game, defense, 'TURNOVER', 'INTERCEPTION', player=by[1].upper() if by else ''))
        elif 'MUFF' in up:  # the kicking team gets it back (to do 27)
            out.append(_alert('turnover', game, offense, 'TURNOVER', 'MUFFED PUNT' if 'PUNT' in up else ''))
        elif 'Fumble' in kind or 'FUMBLE' in up:
            out.append(_alert('big_play', game, defense, 'TURNOVER', 'FUMBLE', player=by[1].upper() if by else ''))
        else:  # on downs, or anything else ESPN calls a turnover: a plain card
            out.append(_alert('turnover', game, defense, 'TURNOVER', 'ON DOWNS' if 'DOWNS' in up or 'Downs' in kind else ''))
    elif yards >= 20 and kind in ('Rush', 'Pass Reception'):
        catch = re.search(r' to ([A-Z][\w.\'-]+)', text) if kind == 'Pass Reception' else None
        out.append(_alert('big_play', game, offense, 'BIG PLAY', f"{yards} YD {'RUN' if kind == 'Rush' else 'RECEPTION'}",
                          yards=yards, play=kind, player=catch[1].upper() if catch else _name(text)))
    for a in out:
        a.setdefault('text', text)
    return out


def football_plays(summary):
    drives = (summary or {}).get('drives') or {}
    return [p for d in drives.get('previous') or [] for p in d.get('plays') or []] + \
        list((drives.get('current') or {}).get('plays') or [])


# ---------- Hockey, soccer, baseball, basketball ----------

def _placeholder(p):
    """ESPN first posts every NHL penalty as type 143 'Penalty Shot Infraction', then renames it (Hooking...) a poll
    or few later."""
    return (p.get('type') or {}).get('id') == '143'


def _pending(p):
    """Not settled yet, so checked again next poll: the placeholder, and a misconduct (ESPN sometimes posts a
    fighting major as 'Misconduct' first, to do 36)."""
    return _placeholder(p) or (p.get('type') or {}).get('text') == 'Misconduct'


PLACEHOLDER_WAIT = 120  # seconds: a placeholder still not renamed after this plays as a plain PENALTY (to do 36)


def hockey(p, game, state=None):
    kind, text = p['type']['text'], p.get('text') or ''
    team = (p.get('team') or {}).get('id')
    if _placeholder(p):
        first = (state if state is not None else {}).setdefault('placeholders', {}).setdefault(p.get('id'), time.time())
        if time.time() - first < PLACEHOLDER_WAIT:
            return []
        state['seen'].add(p.get('id'))  # once, even if ESPN renames it later
        a = _alert('penalty', game, team, 'PENALTY', '', player=_name(text), text=text,
                   minutes=int(p['type'].get('penaltyMinutes') or 2))
        a['sub2'] = f"{a['other']['abbr']} POWER PLAY"
        return [a]
    if 'Penalty Shot' in kind or 'PENALTY SHOT' in text.upper():
        scored = p.get('scoringPlay')
        return [_alert('ps_goal' if scored else 'ps_save', game, team, 'GOAL!' if scored else 'SAVE!',
                       'PENALTY SHOT', player=_name(text), text=text)]
    if p['type'].get('id') == '505' or kind == 'Goal':
        strength = ((p.get('strength') or {}).get('text') or '') + ' ' + ((p.get('shotInfo') or {}).get('text') or '')
        tag = 'EMPTY NET' if 'Empty Net' in strength else 'POWER PLAY' if 'Power Play' in strength else \
            'SHORTHANDED' if 'Shorthanded' in strength else ''  # an overtime goal is a plain goal (to do 36)
        a = _alert('empty_net' if tag == 'EMPTY NET' else 'goal_hockey', game, team, 'GOAL!', '', tag=tag,
                   player=_name(text), text=text)
        a['sub'] = f"{a['team']['abbr']} SCORES"
        return [a]
    minutes = p.get('penaltyMinutes') or p['type'].get('penaltyMinutes')  # ESPN keeps it on the type
    if minutes and 'Misconduct' not in (kind, p['type'].get('penaltyType')):  # a misconduct gives no power play
        a = _alert('penalty', game, team, 'PENALTY', kind.upper(), player=_name(text), text=text,
                   minutes=int(minutes))
        a['sub2'] = f"{a['other']['abbr']} POWER PLAY"
        return [a]
    return []


def soccer(k, game):
    kind, text = k['type']['text'], k.get('text') or ''
    team = (k.get('team') or {}).get('id')
    who = re.match(r'(?:Goal!.*?\.\s*)?([^(]+?)\s*\(', text)
    listed = ((k.get('participants') or [{}])[0].get('athlete') or {}).get('displayName')  # own goals have no '(Team)'
    player = listed or (who[1].strip() if who else '')
    if kind == 'Own Goal' or k.get('ownGoal') or 'OWN GOAL' in text.upper():
        return [_alert('own_goal', game, team, 'OWN GOAL', player=player, text=text)]
    if kind.startswith('Penalty'):
        result = kind.split('-')[-1].strip().upper()  # SCORED, SAVED, MISSED
        k2 = {'SCORED': 'pk_goal', 'SAVED': 'pk_save'}.get(result, 'pk_miss')
        return [_alert(k2, game, team, {'pk_goal': 'GOAL!', 'pk_save': 'SAVED', 'pk_miss': 'MISSED'}[k2], 'PENALTY',
                       player=player, text=text)]
    if kind == 'Goal' or k.get('scoringPlay'):
        return [_alert('goal_soccer', game, team, 'GOAL!', player=player, text=text)]
    if kind in ('Yellow Card', 'Red Card'):
        second = 'second yellow' in text.lower()
        red = kind == 'Red Card' or second
        return [_alert('red_card' if red else 'yellow_card', game, team, 'RED CARD' if red else 'YELLOW CARD',
                       player=player, text=text, second_yellow=second)]
    return []


def baseball(p, game):
    text = p.get('text') or ''
    if not p.get('scoringPlay'):
        return []
    team = (p.get('team') or {}).get('id')
    if 'homered' in text or 'home run' in text.lower():
        feet = re.search(r'(\d{3}) (feet|ft)', text)
        return [_alert('home_run', game, team, 'HOME RUN', f"{feet[1]} FT" if feet else '',
                       player=_name(text), text=text)]
    runs = p.get('scoreValue') or 1
    return [_alert('run_scored', game, team, 'RUN SCORES', f'+{runs}', runs=runs, text=text)]


# ---------- Detection ----------

def _plays(raw, sport):
    s = (raw or {}).get('summary') or {}
    if sport == 'football':
        return football_plays(s)
    if sport == 'soccer':
        return s.get('keyEvents') or []
    return s.get('plays') or []


def milestones(raw, game, fired):
    """Basketball: 30 points and every 10 after, double-double, triple-double, 10 rebounds, 10 assists."""
    out = []
    for team in ((raw or {}).get('summary') or {}).get('boxscore', {}).get('players') or []:
        if team['team']['abbreviation'] != game['left']['abbr']:
            continue  # our team (or the away team in a championship)
        labels = team['statistics'][0]['labels']
        for a in team['statistics'][0]['athletes']:
            row = dict(zip(labels, a.get('stats') or []))
            num = {k: int(row[k]) for k in ('PTS', 'REB', 'AST', 'STL', 'BLK') if str(row.get(k, '')).isdigit()}
            name = _name(a['athlete'].get('shortName') or a['athlete'].get('displayName'))
            hits = [f"{n} PTS" for n in range(30, num.get('PTS', 0) + 1, 10)]
            hits += ['10 REB'] * (num.get('REB', 0) >= 10) + ['10 AST'] * (num.get('AST', 0) >= 10)
            tens = sum(v >= 10 for v in num.values())
            hits += ['DOUBLE-DOUBLE'] * (tens >= 2) + ['TRIPLE-DOUBLE'] * (tens >= 3)
            for h in hits:
                if (name, h) not in fired:
                    fired.add((name, h))
                    out.append(_alert('milestone', game, game['left'], h, '', player=name, stats=num))
    return out


DUNK_GAP = 300  # seconds: at most one dunk alert this often (Matt's pick, 2026-11-03); dunks in between are skipped


def dunk(p, raw, game, state):
    """A made dunk by our team (the left side, as with milestones), once per play: the slam dunk, or the alley-oop
    for an alley-oop dunk, with the dunker's name from the box score. At most one every DUNK_GAP seconds of the
    plays' own clock; a dunk inside the gap is skipped, not saved for later."""
    kind = (p.get('type') or {}).get('text') or ''
    if 'Dunk' not in kind or not p.get('scoringPlay') or p.get('id') in state.setdefault('dunks', set()) \
            or str((p.get('team') or {}).get('id')) != str(game['left']['id']):
        return []
    state['dunks'].add(p.get('id'))  # once each, fired or skipped
    try:
        when = datetime.fromisoformat(p['wallclock'].replace('Z', '+00:00')).timestamp()
    except (KeyError, ValueError, AttributeError):
        when = time.time()
    if when - state.get('dunk_at', -DUNK_GAP) < DUNK_GAP:
        return []
    state['dunk_at'] = when
    who = str(((p.get('participants') or [{}])[0].get('athlete') or {}).get('id'))
    name = ''
    for team in (((raw or {}).get('summary') or {}).get('boxscore') or {}).get('players') or []:
        for a in team['statistics'][0]['athletes'] if team.get('statistics') else []:
            if str(a['athlete'].get('id')) == who:
                name = _name(a['athlete'].get('shortName') or a['athlete'].get('displayName'))
    alley = 'Alley Oop' in kind
    return [_alert('dunk', game, game['left'], 'ALLEY-OOP' if alley else 'SLAM DUNK', '',
                   player=name or _name(p.get('text')), alley=alley, text=p.get('text'))]


def detect(prev, game, raw, state):
    """New alerts since the last poll. state: this game's memory (seen plays, what already fired).
    The first look at a game only remembers what's there: no alerts for plays from before we started."""
    if not game.get('id') or game['state'] not in ('in', 'post'):
        return []
    from .games import close_late  # games imports this module
    if state.get('game') != game['id']:
        ours = state.get('ours')
        state.clear()
        state.update(ours=ours, game=game['id'], seen=set(), fired=set(), run=[None, 0], first=True)
    sport, out = game['sport'], []
    plays = _plays(raw, sport)
    new = list({p.get('id'): p for p in plays if p.get('id') not in state['seen']}.values())  # a play can be listed twice
    state['seen'].update(p.get('id') for p in new if not (sport == 'hockey' and _pending(p)))  # re-check until renamed
    first = state.pop('first', False)
    if first:
        if sport == 'basketball':
            milestones(raw, game, state['fired'])  # remember milestones already reached
            state['dunks'] = {p.get('id') for p in plays if 'Dunk' in ((p.get('type') or {}).get('text') or '')}
        state['close'] = close_late(game) if game['state'] == 'in' else True
        state['label'] = game.get('label')
        state['so_seen'] = {k['id'] for k in (game.get('shootout') or {}).get('kicks', [])}
        return []
    last = state.get('score') or (None, None)
    for p in new:
        if sport == 'football':
            score = (p.get('awayScore'), p.get('homeScore'))
            scorer = None
            if None not in last and None not in score and score != last:
                home = game['left'] if game['left']['home'] else game['right']
                away = game['right'] if home is game['left'] else game['left']
                scorer = home['id'] if score[1] > last[1] else away['id']
            last = score
            found = football(p, game, scorer)
            if any(a['kind'].startswith('td_') for a in found) and not any(
                    a['kind'] in ('extra_point', 'two_point', 'two_point_fail') for a in found) and 'POINT' not in (p.get('text') or '').upper():
                state.setdefault('pat', {})[p['id']] = found[0]['team']['abbr']  # watch for the try in later polls
            out += found
        elif sport == 'hockey':
            if (p.get('period') or {}).get('displayValue') != 'SO':  # shootout shots are handled below
                out += hockey(p, game, state)
        elif sport == 'soccer':
            if not p.get('shootout') and ((p.get('period') or {}).get('number') or 0) < 5:  # nor shootout kicks
                out += soccer(p, game)
        elif sport == 'baseball':
            out += baseball(p, game)
        elif sport == 'basketball' and p.get('scoringPlay'):
            team, pts = (p.get('team') or {}).get('id'), p.get('scoreValue') or 0
            run = state['run']
            run[:] = [team, run[1] + pts] if run[0] == team else [team, pts]
            if run[1] >= 10 and ('run', run[0]) not in state['fired']:
                state['fired'].add(('run', run[0]))
                a = _alert('big_run', game, team, f'{run[1]}-0 RUN', '')
                a['sub'] = f"{a['team']['abbr']} ON A RUN"
                out.append(a)
            if run[1] < 10:
                state['fired'].discard(('run', team))
    state['score'] = last
    for p in plays if state.get('pat') else []:
        if p.get('id') in state['pat'] and 'POINT' in (p.get('text') or '').upper():
            abbr = state['pat'].pop(p['id'])
            out += point_after(p, game, game['left']['id'] if game['left']['abbr'] == abbr else game['right']['id'])
    so = game.get('shootout')
    for i, k in enumerate((so or {}).get('kicks', [])):  # each shootout kick, both teams' (to do 34)
        if k['id'] in state.setdefault('so_seen', set()):
            continue
        state['so_seen'].add(k['id'])
        done = so['kicks'][:i + 1]
        tally = {sd: [x['scored'] for x in done if x['side'] == sd] for sd in ('left', 'right')}
        out.append(_alert('so_goal' if k['scored'] else 'so_miss', game, game[k['side']], k['how'], 'SHOOTOUT',
                          player=k['name'], so=dict(tally, rounds=so['rounds'])))
    if sport == 'basketball':
        for p in plays:  # every play, every poll: ESPN often relabels a layup or tip as a dunk a few minutes later
            out += dunk(p, raw, game, state)
        out += milestones(raw, game, state['fired'])
    if sport == 'football' and game.get('red_zone') and not (prev or {}).get('red_zone'):
        poss = game['left'] if game.get('possession') == 'left' else game['right']
        out.append(_alert('red_zone', game, poss, 'RED ZONE', game.get('spot', '')))
    if game['state'] == 'in':
        if close_late(game) and not state.get('close'):
            out.append(_alert('close_game', game, game['left'], 'CLOSE GAME', game.get('label', '')))
        state['close'] = state.get('close') or close_late(game)
        # breaks (halftime, end of a period) get the break summary slide instead of an alert
    if game['state'] == 'post' and (prev or {}).get('state') == 'in' and 'final' not in state['fired']:
        state['fired'].add('final')
        left, right = game['left'], game['right']
        home, away = (left, right) if left['home'] else (right, left)
        if sport == 'baseball' and home['score'] > away['score'] and (prev or {}).get('period', 0) >= 9 \
                and str((prev or {}).get('detail', '')).upper().startswith('BOT'):
            out.append(_alert('walk_off', game, home, 'WALK-OFF', 'WIN!'))
        from .games import so_winner
        if state.get('ours') and (left['score'] > right['score'] or so_winner(game) == 'left'):  # a shootout win counts
            out.append(_alert('win', game, left, 'WIN', f"{left['score']}-{right['score']}"))
    return out


# ---------- Test mode: one sample per row of the spec's alert table ----------

def _sample_game(sport, left=('MIN', ['4f2683', 'ffc62f'], 21), right=('GB', ['204e32', 'ffb612'], 17)):
    names = {'football': ('VIKINGS', 'PACKERS')}.get(sport, (None, None))
    league = {'football': 'nfl', 'hockey': 'nhl', 'baseball': 'mlb', 'basketball': 'nba'}.get(sport, 'team')
    side = lambda abbr, colors, score, tid, home: {
        'abbr': abbr, 'colors': colors, 'score': score, 'id': tid, 'home': home, 'name': names[not home],
        'logo': f'https://a.espncdn.com/i/teamlogos/{league}/500/scoreboard/{abbr.lower()}.png' if league != 'team' else None}
    return {'id': 'sample', 'sport': sport, 'league': league, 'left': side(*left, '1', True),
            'right': side(*right, '2', False)}


def _s(kind, sport, label, sub='', team='left', **extra):
    g = _sample_game(sport, **({'left': ('MIN', ['154734', 'a6192e'], 3), 'right': ('DAL', ['006847', '8f8f8c'], 2)}
                               if sport == 'hockey' else
                               {'left': ('MIN', ['585958', '9bcee3'], 2), 'right': ('SKC', ['002f65', 'a7c6ed'], 1)}
                               if sport == 'soccer' else
                               {'left': ('MIN', ['031f40', 'e20e32'], 5), 'right': ('CLE', ['002b5c', 'e31937'], 4)}
                               if sport == 'baseball' else
                               {'left': ('MIN', ['266092', '79bc43'], 112), 'right': ('DEN', ['0e2240', 'fec524'], 108)}
                               if sport == 'basketball' else {}))
    return dict(_alert(kind, g, g[team]['id'], label, sub, **extra), mn=True)


MNUFC_LOGO = 'https://a.espncdn.com/i/teamlogos/soccer/500/17362.png'  # MLS logos go by team id, not abbreviation

SAMPLES = {
    'Rushing TD': _s('td_rush', 'football', 'TOUCHDOWN', '12 YD RUN', player='A.JONES', yards=12),
    'Receiving TD': _s('td_pass', 'football', 'TOUCHDOWN', '41 YD PASS', player='J.JEFFERSON', yards=41),
    'Kick return TD': _s('td_return', 'football', 'TOUCHDOWN', '98 YD RETURN', player='K.NWANGWU', yards=98),
    'Pick six': _s('td_defense', 'football', 'TOUCHDOWN', 'PICK SIX', yards=37),
    'Field goal good': _s('fg_good', 'football', 'GOOD!', '52 YD FIELD GOAL', yards=52),
    'Field goal wide left': _s('fg_miss', 'football', 'NO GOOD', 'WIDE LEFT', reason='WIDE LEFT', team='right'),
    'Field goal wide right': _s('fg_miss', 'football', 'NO GOOD', 'WIDE RIGHT', reason='WIDE RIGHT', team='right'),
    'Field goal short': _s('fg_miss', 'football', 'NO GOOD', 'SHORT', reason='SHORT', team='right'),
    'Field goal hits upright': _s('fg_miss', 'football', 'NO GOOD', 'HIT UPRIGHT', reason='HIT UPRIGHT', team='right'),
    'Field goal hits crossbar': _s('fg_miss', 'football', 'NO GOOD', 'HIT CROSSBAR', reason='HIT CROSSBAR', team='right'),
    'Field goal missed, no reason': _s('fg_miss', 'football', 'NO GOOD', '', reason='', team='right'),
    'Blocked kick': _s('blocked', 'football', 'BLOCKED!', 'FIELD GOAL', team='right'),
    'Extra point': _s('extra_point', 'football', 'EXTRA POINT'),
    '2-point conversion': _s('two_point', 'football', '2-PT GOOD'),
    '2-point try fails': _s('two_point_fail', 'football', 'NO GOOD', team='right'),
    'Safety': _s('safety', 'football', 'SAFETY', '+2'),
    'Big play (your player)': dict(_s('big_play', 'football', 'BIG PLAY', '38 YD RECEPTION', player='J.JEFFERSON',
                                      play='Pass Reception', yards=38), fantasy='mine'),
    'Interception': _s('big_play', 'football', 'TURNOVER', 'INTERCEPTION', player='H.SMITH'),
    'Fumble': _s('big_play', 'football', 'TURNOVER', 'FUMBLE', player='B.CASHMAN'),
    'Turnover': _s('turnover', 'football', 'TURNOVER', 'ON DOWNS'),
    'Red zone': dict(_s('red_zone', 'football', 'RED ZONE', 'GB 14', player='J.ADDISON'), fantasy='mine'),
    'Hockey goal': _s('goal_hockey', 'hockey', 'GOAL!', 'MIN SCORES', player='K.KAPRIZOV'),
    'Empty-net goal': _s('empty_net', 'hockey', 'GOAL!', 'MIN SCORES', tag='EMPTY NET', player='J.ERIKSSON EK'),
    'Power-play goal': _s('goal_hockey', 'hockey', 'GOAL!', 'MIN SCORES', tag='POWER PLAY', player='M.ZUCCARELLO'),
    'Shorthanded goal': _s('goal_hockey', 'hockey', 'GOAL!', 'MIN SCORES', tag='SHORTHANDED', player='M.FOLIGNO'),
    'Penalty': dict(_s('penalty', 'hockey', 'PENALTY', 'TRIPPING', team='right', player='J.BENN', minutes=2),
                    sub2='MIN POWER PLAY'),
    'Penalty shot goal': _s('ps_goal', 'hockey', 'GOAL!', 'PENALTY SHOT', player='K.KAPRIZOV'),
    'Penalty shot save': _s('ps_save', 'hockey', 'SAVE!', 'PENALTY SHOT', team='right', player='J.ROBERTSON'),
    'Soccer goal': _s('goal_soccer', 'soccer', 'GOAL!', 'MIN SCORES', player='K.YEBOAH'),
    'Penalty kick scored': _s('pk_goal', 'soccer', 'GOAL!', 'PENALTY', player='R.LOD'),
    'Penalty kick saved': _s('pk_save', 'soccer', 'SAVED', 'PENALTY', team='right', player='D.ST CLAIR'),
    'Penalty kick missed': _s('pk_miss', 'soccer', 'MISSED', 'PENALTY', team='right'),
    'Own goal': _s('own_goal', 'soccer', 'OWN GOAL', team='right', player='J.DAVIS'),
    'Yellow card': _s('yellow_card', 'soccer', 'YELLOW CARD', team='right', player='E.THOMMY'),
    'Red card': _s('red_card', 'soccer', 'RED CARD', team='right', player='E.THOMMY'),
    'Second yellow': _s('red_card', 'soccer', 'RED CARD', team='right', player='E.THOMMY', second_yellow=True),
    'Home run': _s('home_run', 'baseball', 'HOME RUN', '431 FT', player='B.BUXTON'),
    'Walk-off': _s('walk_off', 'baseball', 'WALK-OFF', 'WIN!'),
    'Run scored': _s('run_scored', 'baseball', 'RUN SCORES', '+1', runs=1),
    'Milestone': _s('milestone', 'basketball', '40 PTS', '', player='A.EDWARDS'),
    '10 rebounds': _s('milestone', 'basketball', '10 REB', '', player='R.GOBERT', stats={'PTS': 8, 'REB': 10}),
    '10 assists': _s('milestone', 'basketball', '10 AST', '', player='M.CONLEY', stats={'PTS': 12, 'AST': 10}),
    'Double-double': _s('milestone', 'basketball', 'DOUBLE-DOUBLE', '', player='J.RANDLE',
                        stats={'PTS': 24, 'REB': 12, 'AST': 6}),
    'Triple-double': _s('milestone', 'basketball', 'TRIPLE-DOUBLE', '', player='J.RANDLE',
                        stats={'PTS': 21, 'REB': 11, 'AST': 10}),
    'Slam dunk': _s('dunk', 'basketball', 'SLAM DUNK', '', player='A.EDWARDS'),
    'Alley-oop': _s('dunk', 'basketball', 'ALLEY-OOP', '', player='R.GOBERT', alley=True),
    'Big run': _s('big_run', 'basketball', '12-0 RUN', 'MIN ON A RUN'),
    'Shootout goal (soccer)': _s('so_goal', 'soccer', 'SCORES', 'SHOOTOUT', player='K.YEBOAH',
                                 so={'left': [True, True, False, True], 'right': [True, False, True], 'rounds': 5}),
    'Shootout miss (soccer)': _s('so_miss', 'soccer', 'MISSED', 'SHOOTOUT', team='right', player='C.ROLDAN',
                                 so={'left': [True, True, True], 'right': [True, False, True, False], 'rounds': 5}),
    'Shootout goal (hockey)': _s('so_goal', 'hockey', 'SCORES', 'SHOOTOUT', player='K.KAPRIZOV',
                                 so={'left': [False, True], 'right': [False], 'rounds': 3}),
    'Shootout save (hockey)': _s('so_miss', 'hockey', 'SAVED', 'SHOOTOUT', team='right', player='J.ROBERTSON',
                                 so={'left': [False, True], 'right': [False, False], 'rounds': 3}),
    'Football win': _s('win', 'football', 'WIN', '21-17'),
    'Hockey win': _s('win', 'hockey', 'WIN', '3-2'),
    'Soccer win': (lambda a: dict(a, league='mls', team=dict(a['team'], logo=MNUFC_LOGO),
                                  left=dict(a['left'], logo=MNUFC_LOGO)))(_s('win', 'soccer', 'WIN', '2-1')),
    'Baseball win': _s('win', 'baseball', 'WIN', '5-4'),
    'Basketball win': _s('win', 'basketball', 'WIN', '112-108'),
    'Close game late': _s('close_game', 'football', 'CLOSE GAME', 'Q4 2:14'),
    'Fantasy odds flip': fantasy_flip('EMPIRE LEAGUE', 'MEIGHB', 'MCKINN', 0.45, 0.53),
}
