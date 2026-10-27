"""Alerts: what just happened in a live game, worked out by comparing each poll of ESPN with the one before.
Every alert is something the data confirms; when a detail is missing the alert falls back to a plain version
(a missed field goal with no reason listed is just "NO GOOD")."""
import re


ORD = {1: '1ST', 2: '2ND', 3: '3RD', 4: '4TH'}


def _side(game, team_id):
    """(scoring side, other side) for an ESPN team id; left when unknown."""
    if str(team_id) == str(game['right']['id']):
        return game['right'], game['left']
    return game['left'], game['right']


def _alert(kind, game, team, label, sub='', **extra):
    side, other = _side(game, team) if not isinstance(team, dict) else (team, game['right'] if team is game['left'] else game['left'])
    return {'kind': kind, 'sport': game['sport'], 'label': label, 'sub': sub, 'game_id': game['id'],
            'team': {k: side[k] for k in ('abbr', 'colors', 'score')},
            'other': {k: other[k] for k in ('abbr', 'colors', 'score')},
            'left': {k: game['left'][k] for k in ('abbr', 'colors', 'score')},
            'right': {k: game['right'][k] for k in ('abbr', 'colors', 'score')}, **extra}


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
            out.append(_alert('td_return', game, team, 'TOUCHDOWN', f"{yards} YD {'KICK' if 'Kickoff' in kind else 'PUNT'} RETURN",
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
        what = 'INTERCEPTION' if 'Interception' in kind or 'INTERCEPTED' in up else 'FUMBLE'
        by = re.search(r'(?:INTERCEPTED|RECOVERED) by ([A-Z][\w.\'-]+)', text, re.I)
        out.append(_alert('big_play', game, defense, 'TURNOVER', what, player=by[1].upper() if by else '', text=text))
    elif yards >= 20 and kind in ('Rush', 'Pass Reception'):
        catch = re.search(r' to ([A-Z][\w.\'-]+)', text) if kind == 'Pass Reception' else None
        out.append(_alert('big_play', game, offense, 'BIG PLAY', f'{yards} YARDS', yards=yards,
                          player=catch[1].upper() if catch else _name(text)))
    for a in out:
        a.setdefault('text', text)
    return out


def football_plays(summary):
    drives = (summary or {}).get('drives') or {}
    return [p for d in drives.get('previous') or [] for p in d.get('plays') or []] + \
        list((drives.get('current') or {}).get('plays') or [])


# ---------- Hockey, soccer, baseball, basketball ----------

def hockey(p, game):
    kind, text = p['type']['text'], p.get('text') or ''
    team = (p.get('team') or {}).get('id')
    if 'Penalty Shot' in kind or 'PENALTY SHOT' in text.upper():
        scored = p.get('scoringPlay')
        return [_alert('ps_goal' if scored else 'ps_save', game, team, 'GOAL!' if scored else 'SAVE!',
                       'PENALTY SHOT', player=_name(text), text=text)]
    if p['type'].get('id') == '505' or kind == 'Goal':
        strength = ((p.get('strength') or {}).get('text') or '') + ' ' + ((p.get('shotInfo') or {}).get('text') or '')
        tag = 'EMPTY NET' if 'Empty Net' in strength else 'POWER PLAY' if 'Power Play' in strength else \
            'SHORTHANDED' if 'Shorthanded' in strength else 'OVERTIME' if (p.get('period') or {}).get('number', 0) > 3 else ''
        a = _alert('empty_net' if tag == 'EMPTY NET' else 'goal_hockey', game, team, 'GOAL!', '', tag=tag,
                   player=_name(text), text=text)
        a['sub'] = f"{a['team']['abbr']} SCORES"
        return [a]
    if p.get('penaltyMinutes'):
        a = _alert('penalty', game, team, 'PENALTY', kind.upper(), player=_name(text), text=text,
                   minutes=int(p['penaltyMinutes'] or 2))
        a['sub2'] = f"{a['other']['abbr']} POWER PLAY"
        return [a]
    return []


def soccer(k, game):
    kind, text = k['type']['text'], k.get('text') or ''
    team = (k.get('team') or {}).get('id')
    who = re.match(r'(?:Goal!.*?\.\s*)?([^(]+?)\s*\(', text)
    player = who[1].strip().upper() if who else ''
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
                    out.append(_alert('milestone', game, game['left'], h, name, player=name))
    return out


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
    state['seen'].update(p.get('id') for p in new)
    first = state.pop('first', False)
    if first:
        if sport == 'basketball':
            milestones(raw, game, state['fired'])  # remember milestones already reached
        state['close'] = close_late(game) if game['state'] == 'in' else True
        state['label'] = game.get('label')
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
                    a['kind'] in ('extra_point', 'two_point') for a in found) and 'POINT' not in (p.get('text') or '').upper():
                state.setdefault('pat', {})[p['id']] = found[0]['team']['abbr']  # watch for the try in later polls
            out += found
        elif sport == 'hockey':
            out += hockey(p, game)
        elif sport == 'soccer':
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
    if sport == 'basketball':
        out += milestones(raw, game, state['fired'])
    if sport == 'football' and game.get('red_zone') and not (prev or {}).get('red_zone'):
        poss = game['left'] if game.get('possession') == 'left' else game['right']
        out.append(_alert('red_zone', game, poss, 'RED ZONE', game.get('spot', '')))
    if game['state'] == 'in':
        if close_late(game) and not state.get('close'):
            out.append(_alert('close_game', game, game['left'], 'CLOSE GAME', game.get('label', '')))
        state['close'] = state.get('close') or close_late(game)
        label = (game.get('label') or '').upper()
        if label != state.get('label') and re.match(r'(HALF|END|INT)', label) and sport != 'baseball':
            out.append(_alert('break', game, game['left'], 'HALFTIME' if 'HALF' in label else label, ''))
        state['label'] = label
    if game['state'] == 'post' and (prev or {}).get('state') == 'in' and 'final' not in state['fired']:
        state['fired'].add('final')
        left, right = game['left'], game['right']
        home, away = (left, right) if left['home'] else (right, left)
        if sport == 'baseball' and home['score'] > away['score'] and (prev or {}).get('period', 0) >= 9 \
                and str((prev or {}).get('detail', '')).upper().startswith('BOT'):
            out.append(_alert('walk_off', game, home, 'WALK-OFF', 'WIN!'))
        if state.get('ours') and left['score'] > right['score']:
            out.append(_alert('win', game, left, 'WIN', f"{left['score']}-{right['score']}"))
    return out
