#Google sign-in and password reset. Both leave the app and come back with a one-time code.
#The visitor returns in a new Streamlit session, so what is needed to finish is kept on the server.
import hashlib
import os
import secrets
import threading
import time
from base64 import urlsafe_b64encode
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

MAX_AGE = 3600  # seconds, the same as Supabase's default for email links
_pending = {}
_lock = threading.Lock()


class LinkExpired(Exception):
    pass


def new_client():
    #one client per visitor: signing in on the shared client in database.py would
    #switch every visitor's queries to this user's session
    return create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_KEY'))


def _url(path: str) -> str:
    return os.getenv('SUPABASE_URL').rstrip('/') + '/auth/v1/' + path


def _headers() -> dict:
    return {'apikey': os.getenv('SUPABASE_SERVICE_KEY')}


def google_enabled() -> bool:
    response = httpx.get(_url('settings'), headers=_headers(), timeout=10)
    response.raise_for_status()
    return bool(response.json().get('external', {}).get('google'))


def _start(kind: str, app_url: str, browser: str, keep: dict = None) -> tuple[str, str]:
    """Remember a flow. Returns the address to come back to, and the code challenge."""
    flow, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    now = time.time()
    with _lock:
        for key in [k for k, v in _pending.items() if now - v['time'] > MAX_AGE]:
            del _pending[key]
        _pending[flow] = {'kind': kind, 'verifier': verifier, 'time': now, 'browser': browser, 'keep': keep or {}}
    digest = hashlib.sha256(verifier.encode()).digest()
    return f'{app_url}/account?flow={flow}', urlsafe_b64encode(digest).decode().rstrip('=')


def google_url(app_url: str, browser: str, keep: dict) -> str:
    back, challenge = _start('google', app_url, browser, keep)
    return _url('authorize') + '?' + urlencode({
        'provider': 'google', 'redirect_to': back, 'code_challenge': challenge, 'code_challenge_method': 's256'})


def send_reset_link(email: str, app_url: str):
    back, challenge = _start('reset', app_url, '')
    response = httpx.post(_url('recover'), params={'redirect_to': back}, headers=_headers(), timeout=20,
                          json={'email': email, 'code_challenge': challenge, 'code_challenge_method': 's256'})
    response.raise_for_status()


def finish(flow: str, code: str, browser: str) -> tuple[str, object, object, dict]:
    """Swap the one-time code for a session. Returns kind, client, user and what was kept."""
    with _lock:
        entry = _pending.pop(flow, None)
    if not entry or time.time() - entry['time'] > MAX_AGE:
        raise LinkExpired()
    if entry['kind'] == 'google' and entry['browser'] != browser:
        raise LinkExpired()  # started in another browser, so not this visitor's sign-in
    client = new_client()
    result = client.auth.exchange_code_for_session({'auth_code': code, 'code_verifier': entry['verifier']})
    return entry['kind'], client, result.user, entry['keep']
