"""Opt-in Google OIDC. Opaque, revocable sessions; no identity supplied by the client."""
import base64
import hashlib
import hmac
import os
import re
from pathlib import Path
import secrets
import sqlite3
import time
from contextlib import contextmanager
from urllib.parse import urlencode, urlsplit

import jwt
import requests
from flask import g, jsonify, redirect, request, current_app

SESSION_COOKIE = '__Host-missora_session'
FLOW_COOKIE = '__Host-missora_oauth'
SESSION_TTL = 7 * 86400
PROVIDER = {'authorize': 'https://accounts.google.com/o/oauth2/v2/auth',
            'token': 'https://oauth2.googleapis.com/token',
            'jwks': 'https://www.googleapis.com/oauth2/v3/certs',
            'issuer': 'https://accounts.google.com'}


def setting(name):
    return current_app.config.get(name, os.environ.get(name, ''))


def enabled():
    return all(setting(key) for key in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'SESSION_SECRET'))


def production():
    return setting('MISSORA_ENV') == 'production'


def validate_startup(app):
    with app.app_context():
        if production():
            if not enabled():
                raise RuntimeError('Production : connexion Google obligatoire.')
            public_url()


def public_url():
    value = str(setting('MISSORA_PUBLIC_URL')).rstrip('/')
    parts = urlsplit(value)
    if (parts.scheme != 'https' or not parts.hostname or parts.path or parts.query or parts.fragment
            or parts.username is not None or parts.password is not None
            or re.search(r'[\s\\]', value)
            or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', parts.hostname)):
        raise ValueError('Configure MISSORA_PUBLIC_URL avec l’origine HTTPS de Missora.')
    # Accessing port also rejects malformed or out-of-range values.
    parts.port
    return value


def provider():
    # Injectable only by the test harness, never from an environment variable or request.
    return current_app.config.get('TEST_OAUTH_PROVIDER', PROVIDER) if current_app.testing else PROVIDER


def digest(value):
    return hmac.new(str(setting('SESSION_SECRET')).encode(), value.encode(), hashlib.sha256).hexdigest()


@contextmanager
def database():
    root = Path(current_app.config.get('DATA_ROOT', 'data')) / '.auth'
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = root / 'sessions.sqlite'
    db = sqlite3.connect(path, timeout=15)
    os.chmod(path, 0o600)
    db.row_factory = sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS sessions
      (token TEXT PRIMARY KEY, uid TEXT, email TEXT, name TEXT, csrf TEXT, expires REAL);
      CREATE TABLE IF NOT EXISTS flows
      (state TEXT PRIMARY KEY, binding TEXT, nonce TEXT, verifier TEXT, expires REAL);''')
    db.execute('DELETE FROM sessions WHERE expires < ?', (time.time(),))
    db.execute('DELETE FROM flows WHERE expires < ?', (time.time(),))
    db.commit()
    try:
        with db:
            yield db
    finally:
        db.close()


def authenticate():
    token = request.cookies.get(SESSION_COOKIE, '')
    if not token:
        return None
    with database() as db:
        row = db.execute('SELECT * FROM sessions WHERE token=? AND expires>?', (digest(token), time.time())).fetchone()
    return dict(row) if row else None


def csrf_valid(identity):
    supplied = request.headers.get('X-CSRF-Token', '')
    origin = request.headers.get('Origin')
    try:
        if origin and origin != public_url():
            return False
    except ValueError:
        return False
    return bool(supplied and hmac.compare_digest(supplied, identity['csrf']))


def revoke(uid):
    with database() as db:
        db.execute('DELETE FROM sessions WHERE uid=?', (uid,))


def register(app):
    @app.before_request
    def protect_api():
        if not enabled() or not request.path.startswith('/api/') or request.path.startswith('/api/auth/'):
            return None
        identity = authenticate()
        if not identity:
            return jsonify(error='Connecte-toi pour accéder à tes données.'), 401
        g.identity = identity
        g.user_id = identity['uid']
        g.user_email = identity['email']
        if request.method not in ('GET', 'HEAD', 'OPTIONS') and not csrf_valid(identity):
            return jsonify(error='La session de sécurité a changé. Recharge la page.'), 403

    @app.after_request
    def private_api(response):
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Vary'] = 'Cookie, Authorization, X-Workspace'
        return response

    @app.get('/api/auth/session')
    def session_info():
        if not enabled():
            return jsonify(enabled=False)
        identity = authenticate()
        admin = identity and current_app.config.get('AUTH_ADMIN_CHECK', lambda email: False)(identity['email'])
        owner = identity and current_app.config.get('AUTH_OWNER_CHECK', lambda email: False)(identity['email'])
        return jsonify(enabled=True, user=({'id': 'local' if owner else identity['uid'], 'email': identity['email'], 'is_admin': bool(admin),
                        'user_metadata': {'full_name': identity['name']}} if identity else None),
                       csrf=identity['csrf'] if identity else None)

    @app.get('/api/auth/google')
    def google_start():
        if not enabled():
            return jsonify(error='Connexion Google désactivée.'), 404
        try:
            origin = public_url()
        except ValueError as error:
            return jsonify(error=str(error)), 503
        state, binding, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
        with database() as db:
            db.execute('INSERT INTO flows VALUES (?,?,?,?,?)', (digest(state), digest(binding), nonce, verifier, time.time() + 600))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        query = {'client_id': setting('GOOGLE_CLIENT_ID'), 'redirect_uri': origin + '/api/auth/google/callback',
                 'response_type': 'code', 'scope': 'openid email profile', 'state': state, 'nonce': nonce,
                 'code_challenge': challenge, 'code_challenge_method': 'S256', 'prompt': 'select_account'}
        response = redirect(provider()['authorize'] + '?' + urlencode(query))
        response.set_cookie(FLOW_COOKIE, binding, max_age=600, secure=True, httponly=True, samesite='Lax', path='/')
        return response

    @app.get('/api/auth/google/callback')
    def google_callback():
        if not enabled():
            return jsonify(error='Connexion Google désactivée.'), 404
        state = request.args.get('state', '')
        binding = request.cookies.get(FLOW_COOKIE, '')
        with database() as db:
            # One-use state, including failures. Binding prevents login CSRF across browsers.
            row = db.execute('DELETE FROM flows WHERE state=? RETURNING *', (digest(state),)).fetchone()
        try:
            if not row or row['expires'] < time.time() or not binding or not hmac.compare_digest(row['binding'], digest(binding)):
                raise ValueError('state')
            if request.args.get('error') or not request.args.get('code'):
                raise ValueError('cancelled')
            origin = public_url()
            p = provider()
            token_response = requests.post(p['token'], timeout=(5, 15), data={
                'client_id': setting('GOOGLE_CLIENT_ID'), 'client_secret': setting('GOOGLE_CLIENT_SECRET'),
                'code': request.args['code'], 'grant_type': 'authorization_code',
                'redirect_uri': origin + '/api/auth/google/callback', 'code_verifier': row['verifier']})
            token_response.raise_for_status()
            encoded = token_response.json()['id_token']
            key = jwt.PyJWKClient(p['jwks']).get_signing_key_from_jwt(encoded).key
            claims = jwt.decode(encoded, key, algorithms=['RS256'], audience=setting('GOOGLE_CLIENT_ID'),
                                issuer=p['issuer'], options={'require': ['exp', 'iat', 'iss', 'aud', 'sub', 'nonce', 'email', 'email_verified']})
            if not isinstance(claims['sub'], str) or not claims['sub'] or not isinstance(claims['email'], str) or '@' not in claims['email']:
                raise ValueError('identity')
            if claims['email_verified'] is not True or not hmac.compare_digest(str(claims['nonce']), row['nonce']):
                raise ValueError('identity')
            if claims.get('azp', setting('GOOGLE_CLIENT_ID')) != setting('GOOGLE_CLIENT_ID'):
                raise ValueError('audience')
            uid = 'google-' + hashlib.sha256(str(claims['sub']).encode()).hexdigest()
            token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
            with database() as db:
                old = request.cookies.get(SESSION_COOKIE)
                if old:
                    db.execute('DELETE FROM sessions WHERE token=?', (digest(old),))
                db.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (digest(token), uid,
                           str(claims['email']).strip().lower(), str(claims.get('name', ''))[:120], csrf, time.time() + SESSION_TTL))
            response = redirect('/')
            response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_TTL, secure=True, httponly=True, samesite='Lax', path='/')
        except (ValueError, TypeError, KeyError, requests.RequestException, jwt.PyJWTError):
            # Never log a code, ID token, claims, credential or provider exception.
            response = redirect('/?auth_error=login_failed')
        response.delete_cookie(FLOW_COOKIE, secure=True, httponly=True, samesite='Lax', path='/')
        return response

    @app.post('/api/auth/logout')
    def logout():
        if not enabled():
            return jsonify(ok=True)
        identity = authenticate()
        if not identity:
            return jsonify(error='Session expirée.'), 401
        if not csrf_valid(identity):
            return jsonify(error='Protection CSRF.'), 403
        with database() as db:
            db.execute('DELETE FROM sessions WHERE token=?', (identity['token'],))
        response = jsonify(ok=True)
        response.delete_cookie(SESSION_COOKIE, secure=True, httponly=True, samesite='Lax', path='/')
        return response
