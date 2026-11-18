"""Admin console: one static page plus a small JSON API. Home Wi-Fi only, no login (v1)."""
import hmac
import json
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from urllib.parse import parse_qs, unquote

from . import extras, games, gif, spotify

log = logging.getLogger(__name__)
CONSOLE = Path(__file__).resolve().parent.parent / 'console' / 'index.html'


def serve(engine, port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype='application/json'):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split('?')[0]
            if path == '/':
                self._send(200, CONSOLE.read_bytes(), 'text/html; charset=utf-8')
            elif path == '/frame.png':
                self._send(200, engine.png(), 'image/png')
            elif path == '/alert.gif':  # an alert, or a slide just after one, fetched by the Pixoo (pixel/gif.py)
                n = parse_qs(self.path.partition('?')[2]).get('n', ['0'])[0]
                data = gif.STORE.get(int(n)) if n.isdigit() else None
                self._send(200, data, 'image/gif') if data else self._send(404, {'error': 'no such GIF'})
            elif path == '/api/state':
                self._send(200, engine.state())
            elif path == '/api/league_teams':  # every team in a league, for Follow a team
                try:
                    self._send(200, games.league_teams(parse_qs(self.path.partition('?')[2]).get('league', [''])[0]))
                except ValueError as e:
                    self._send(400, {'error': str(e)})
                except Exception as e:
                    self._send(502, {'error': f'could not get the teams: {e}'})
            elif path == '/api/live_games':  # the games on right now, for the Live games button
                try:
                    self._send(200, games.live_games())
                except Exception as e:
                    self._send(502, {'error': f'could not get the games: {e}'})
            elif path == '/api/preview':  # a slide drawn from the console's form (messages, countdowns, Christmas)
                q = {k: v[0] for k, v in parse_qs(self.path.partition('?')[2]).items()}
                try:
                    self._send(200, engine.preview(q), 'image/png')
                except (ValueError, KeyError) as e:
                    self._send(400, {'error': str(e)})
            elif path == '/api/recordings':
                self._send(200, engine.recordings())
            elif path == '/spotify/login':  # one-time sign-in, from a browser on the machine running the display
                if not spotify.configured():
                    return self._send(400, {'error': 'add SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET to .env first'})
                self.send_response(302)
                self.send_header('Location', spotify.login_url(port))
                self.end_headers()
            elif path == '/spotify/callback':
                q = parse_qs(self.path.partition('?')[2])
                try:
                    if q.get('error'):
                        raise ValueError(q['error'][0])
                    spotify.finish_login(q['code'][0], q.get('state', [''])[0], port)
                    engine.feeds['spotify'].refresh() if 'spotify' in engine.feeds else None
                except (ValueError, KeyError, OSError) as e:
                    return self._send(400, {'error': f'Spotify sign-in failed: {e}'})
                self.send_response(302)
                self.send_header('Location', '/#settings')
                self.end_headers()
            elif path == '/api/photos':
                self._send(200, {'photos': extras.photo_list()})
            elif path.startswith('/photos/'):  # a photo, small, for picking its crop
                try:
                    w = parse_qs(self.path.partition('?')[2]).get('w', ['480'])[0]
                    self._send(200, extras.photo_thumb(unquote(path[len('/photos/'):]), min(960, max(40, int(w)))), 'image/jpeg')
                except (ValueError, OSError):
                    self._send(404, {'error': 'not found'})
            else:
                self._send(404, {'error': 'not found'})

        def do_POST(self):
            if self.path.startswith('/api/photo_upload'):  # one picture, sent as it is (not JSON)
                try:
                    size = int(self.headers.get('Content-Length', 0))
                    if size > extras.UPLOAD_MAX:
                        raise ValueError('photos can be up to 25 MB')
                    name = parse_qs(self.path.partition('?')[2]).get('name', [''])[0]
                    saved = extras.save_upload(name, self.rfile.read(size))
                    if 'photos' in engine.feeds:
                        engine.feeds['photos'].refresh()
                    return self._send(200, {'ok': True, 'name': saved})
                except ValueError as e:
                    return self._send(400, {'error': str(e)})
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 65536)))
                if not isinstance(body, dict):
                    raise ValueError('expected an object')
                if self.path == '/api/settings':
                    with engine.lock:
                        engine.settings.update_from(body)
                        engine.settings_changed(body)
                elif self.path == '/api/action':
                    engine.action(body)
                elif self.path == '/api/grocery':  # the iPhone Shortcut sends the Reminders list here
                    token = os.environ.get('SHORTCUT_TOKEN')
                    if token and not hmac.compare_digest(self.headers.get('X-Token', ''), token):
                        return self._send(403, {'error': 'wrong token'})
                    items = body.get('items')
                    if isinstance(items, str):  # a Shortcut list often arrives as one string, a line per item
                        items = items.splitlines()
                    if not isinstance(items, list):
                        raise ValueError('send {"items": [...]}')
                    with engine.lock:
                        engine.store['grocery'] = {'items': [str(i).strip()[:60] for i in items if str(i).strip()][:60],
                                                   'updated': time.time()}
                        engine.store.save()
                    return self._send(200, {'ok': True, 'items': len(engine.store['grocery']['items'])})
                else:
                    return self._send(404, {'error': 'not found'})
                self._send(200, engine.state())
            except (ValueError, KeyError, StopIteration) as e:
                self._send(400, {'error': str(e) or 'bad request'})
            except Exception as e:  # e.g. Sleeper unreachable during a lookup
                log.exception('console request failed')
                self._send(502, {'error': f'could not complete that: {e}'})

    server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
    threading.Thread(target=server.serve_forever, name='console', daemon=True).start()
    log.info('console on http://localhost:%s', port)
