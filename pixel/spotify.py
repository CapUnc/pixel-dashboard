"""Spotify now playing: Matt's account only, through his own developer app (SPOTIFY_CLIENT_ID / _SECRET in .env).
He signs in once from the console on the Mac; the refresh token is kept in data/spotify.json (or
SPOTIFY_REFRESH_TOKEN), and the feed polls every 10 s while music plays, every 60 s otherwise."""
import base64
import io
import json
import os
import secrets
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

import requests
from PIL import Image

from .feeds import Feed

TOKEN_FILE = Path(__file__).resolve().parent.parent / 'data' / 'spotify.json'
SCOPES = 'user-read-currently-playing user-read-playback-state'
ACCOUNTS = 'https://accounts.spotify.com'
_state, _access = set(), {'token': None, 'expires': 0.0}


def redirect_uri(port):
    """Must match the app's Redirect URI exactly; Spotify takes 127.0.0.1, not localhost."""
    return f'http://127.0.0.1:{port}/spotify/callback'


def configured():
    return bool(os.environ.get('SPOTIFY_CLIENT_ID') and os.environ.get('SPOTIFY_CLIENT_SECRET'))


def _refresh_token():
    try:
        return json.loads(TOKEN_FILE.read_text())['refresh_token']
    except (OSError, ValueError, KeyError):
        return os.environ.get('SPOTIFY_REFRESH_TOKEN')


def connected():
    return configured() and bool(_refresh_token())


def login_url(port):
    state = secrets.token_urlsafe(16)
    _state.add(state)
    return f'{ACCOUNTS}/authorize?' + urlencode({
        'client_id': os.environ['SPOTIFY_CLIENT_ID'], 'response_type': 'code', 'redirect_uri': redirect_uri(port),
        'scope': SCOPES, 'state': state})


def _token_request(data):
    basic = base64.b64encode(f"{os.environ['SPOTIFY_CLIENT_ID']}:{os.environ['SPOTIFY_CLIENT_SECRET']}".encode()).decode()
    r = requests.post(f'{ACCOUNTS}/api/token', data=data, headers={'Authorization': f'Basic {basic}'}, timeout=15)
    r.raise_for_status()
    return r.json()


def finish_login(code, state, port):
    """The callback after Matt approves: trade the code for tokens and keep the refresh token."""
    if state not in _state:
        raise ValueError('unexpected sign-in (state mismatch): start again from the console')
    _state.discard(state)
    tokens = _token_request({'grant_type': 'authorization_code', 'code': code, 'redirect_uri': redirect_uri(port)})
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps({'refresh_token': tokens['refresh_token']}))
    os.chmod(TOKEN_FILE, 0o600)
    _access.update(token=tokens['access_token'], expires=time.time() + tokens.get('expires_in', 3600) - 60)


def _access_token():
    if _access['token'] and time.time() < _access['expires']:
        return _access['token']
    tokens = _token_request({'grant_type': 'refresh_token', 'refresh_token': _refresh_token()})
    if tokens.get('refresh_token'):  # Spotify sometimes rotates it
        TOKEN_FILE.write_text(json.dumps({'refresh_token': tokens['refresh_token']}))
    _access.update(token=tokens['access_token'], expires=time.time() + tokens.get('expires_in', 3600) - 60)
    return _access['token']


@lru_cache(maxsize=32)
def album_art(url, size=36):
    """The album cover shrunk to size x size for the LEDs."""
    img = Image.open(io.BytesIO(requests.get(url, timeout=15).content)).convert('RGB')
    return img.resize((size, size), Image.LANCZOS)


def fetch_now_playing():
    """What's playing on Matt's account: song, artist, cover and position, or None when nothing is."""
    if not connected():
        return None
    r = requests.get('https://api.spotify.com/v1/me/player/currently-playing',
                     headers={'Authorization': f'Bearer {_access_token()}'}, timeout=15)
    if r.status_code == 204 or not r.content:
        return None
    r.raise_for_status()
    data = r.json()
    item = data.get('item') or {}
    if not item or data.get('currently_playing_type') not in ('track', 'episode'):
        return None
    images = (item.get('album') or item.get('show') or {}).get('images') or []
    artists = [a['name'] for a in item.get('artists') or []]
    artist = artists[0] if artists else (item.get('show') or {}).get('name', '')  # the first artist: one short line
    return {'title': item.get('name', ''), 'artist': artist, 'is_playing': bool(data.get('is_playing')),
            'art': album_art(images[-1 if len(images) < 2 else -2]['url']) if images else None,
            'progress_ms': data.get('progress_ms') or 0, 'duration_ms': item.get('duration_ms') or 0,
            'fetched_at': time.time()}


def spotify_feed():
    return Feed('Spotify', fetch_now_playing, lambda d: 10 if d and d['is_playing'] else 60, stale_after=600)
