import time
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
import server
from src import google_auth


class AuthFixture:
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.previous = dict(server.app.config)
        self.addCleanup(lambda: (server.app.config.clear(), server.app.config.update(self.previous)))
        server.app.config.update(TESTING=True, DATA_ROOT=self.tmp.name + '/data', OUTPUT_ROOT=self.tmp.name + '/output',
            GOOGLE_CLIENT_ID='test-client', GOOGLE_CLIENT_SECRET='test-fixture', SESSION_SECRET='test-fixture-session-secret',
            MISSORA_PUBLIC_URL='https://missora.test')
        self.client = server.app.test_client()

    def login(self, client=None, email='alice@example.test', sub='alice', changes=None, signing_key=None):
        client = client or self.client
        start = client.get('/api/auth/google', base_url='https://missora.test')
        query = parse_qs(urlsplit(start.location).query)
        claims = {'sub': sub, 'email': email, 'email_verified': True, 'name': 'Test',
                  'iss': google_auth.PROVIDER['issuer'], 'aud': 'test-client', 'nonce': query['nonce'][0],
                  'iat': int(time.time()), 'exp': int(time.time()) + 300}
        claims.update(changes or {})
        encoded = jwt.encode(claims, signing_key or self.key, algorithm='RS256', headers={'kid': 'fake'})
        response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {'id_token': encoded})
        with patch('src.google_auth.requests.post', return_value=response), \
             patch('src.google_auth.jwt.PyJWKClient.get_signing_key_from_jwt', return_value=SimpleNamespace(key=self.key.public_key())):
            callback = client.get('/api/auth/google/callback?state=' + query['state'][0] + '&code=fake', base_url='https://missora.test')
        return callback, query

    def info(self, client=None):
        return (client or self.client).get('/api/auth/session', base_url='https://missora.test').json


class GoogleAuthTests(AuthFixture, unittest.TestCase):
    def test_disabled_with_each_missing_setting_and_local_mode_unchanged(self):
        for name in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'SESSION_SECRET'):
            value = server.app.config[name]
            server.app.config[name] = ''
            self.assertEqual(self.info(), {'enabled': False})
            self.assertEqual(self.client.get('/api/auth/google').status_code, 404)
            with patch.object(server, 'SUPABASE_URL', ''):
                self.assertEqual(self.client.get('/api/profile').json['user_id'], 'local')
            server.app.config[name] = value

    def test_login_secure_cookie_csrf_logout_revocation(self):
        response, query = self.login()
        self.assertIn('S256', query['code_challenge_method'])
        cookie = response.headers.getlist('Set-Cookie')[0]
        for flag in ('Secure', 'HttpOnly', 'SameSite=Lax', 'Path=/'):
            self.assertIn(flag, cookie)
        info = self.info()
        self.assertEqual(info['user']['email'], 'alice@example.test')
        self.assertNotIn('access_token', str(info))
        self.assertEqual(self.client.put('/api/profile/truth', json={}, base_url='https://missora.test').status_code, 403)
        self.assertEqual(self.client.post('/api/auth/logout', base_url='https://missora.test').status_code, 403)
        old = self.client.get_cookie(google_auth.SESSION_COOKIE, domain='missora.test').value
        headers = {'X-CSRF-Token': info['csrf']}
        self.assertEqual(self.client.post('/api/auth/logout', headers=headers, base_url='https://missora.test').status_code, 200)
        self.client.set_cookie(google_auth.SESSION_COOKIE, old, domain='missora.test', secure=True)
        self.assertEqual(self.client.get('/api/profile', base_url='https://missora.test').status_code, 401)

    def test_forged_claims_nonce_audience_issuer_expiry_and_signature(self):
        for changes in ({'nonce': 'wrong'}, {'aud': 'other'}, {'iss': 'https://evil.test'},
                        {'email_verified': False}, {'exp': 1}, {'azp': 'other'}):
            with self.subTest(changes=changes):
                client = server.app.test_client()
                response, _ = self.login(client, changes=changes)
                self.assertIn('auth_error', response.location)
                self.assertIsNone(self.info(client)['user'])
        response, _ = self.login(signing_key=rsa.generate_private_key(public_exponent=65537, key_size=2048))
        self.assertIn('auth_error', response.location)

    def test_missing_state_binding_and_replay(self):
        start = self.client.get('/api/auth/google', base_url='https://missora.test')
        state = parse_qs(urlsplit(start.location).query)['state'][0]
        other = server.app.test_client()
        with patch('src.google_auth.requests.post') as exchange:
            self.assertIn('auth_error', other.get('/api/auth/google/callback?code=x&state=' + state).location)
            self.assertIn('auth_error', self.client.get('/api/auth/google/callback?code=x&state=' + state).location)
            self.assertIn('auth_error', self.client.get('/api/auth/google/callback?code=x').location)
            exchange.assert_not_called()
        self.assertIsNone(self.info()['user'])

    def test_csrf_origin_and_every_api_route_is_authenticated(self):
        # Enumerating actual routes catches future forgotten require_auth decorators.
        anonymous = server.app.test_client()
        for rule in server.app.url_map.iter_rules():
            if rule.rule.startswith('/api/') and not rule.rule.startswith('/api/auth/'):
                path = rule.rule.replace('<path:filepath>', 'output/example.pdf').replace('<int:app_id>', '1')
                for token in ('profile_id', 'template_id', 'kind'):
                    path = path.replace('<' + token + '>', 'example')
                for method in rule.methods - {'OPTIONS', 'HEAD'}:
                    self.assertEqual(anonymous.open(path, method=method).status_code, 401, (path, method))
        self.login()
        csrf = self.info()['csrf']
        result = self.client.put('/api/profile/preferences', json={'cities': ['Lyon']}, base_url='https://missora.test', headers={'X-CSRF-Token': csrf, 'Origin': 'https://evil.test'})
        self.assertEqual(result.status_code, 403)

    def test_admin_uses_existing_data_in_place_and_ignores_workspace(self):
        root = Path(self.tmp.name) / 'data'
        root.mkdir(exist_ok=True)
        (root / 'truth.json').write_text('{"profile":{"name":"Owner"},"experiences":[]}')
        with patch.object(server, 'ADMIN_EMAILS', {'owner@example.test'}):
            self.login(email='owner@example.test')
            result = self.client.get('/api/profile/truth', headers={'X-Workspace': 'a' * 32}, base_url='https://missora.test')
            self.assertEqual(result.json['profile']['name'], 'Owner')
            self.assertFalse((root / 'users').exists())

    def test_expired_sessions_are_rejected(self):
        self.login()
        with patch('src.google_auth.time.time', return_value=time.time() + google_auth.SESSION_TTL + 1):
            self.assertEqual(self.client.get('/api/profile', base_url='https://missora.test').status_code, 401)

    def test_owner_offer_ranking_is_identical_in_local_and_google_modes(self):
        import json
        root = Path(self.tmp.name) / 'data'
        root.mkdir(exist_ok=True)
        for name in ('truth.json', 'search_profile.json', 'scan_results.json'):
            source = Path('data') / name
            # The scan cache is untracked and can be absent in a fresh worktree.
            if name == 'scan_results.json' and not source.exists():
                source = Path('dashboard/public/scan_results.json')
            (root / name).write_bytes(source.read_bytes())
        def signature(response):
            self.assertEqual(response.status_code, 200)
            return [(o['id'], o.get('score'), o.get('fit_status'), o.get('fit_tier'), o.get('opportunity_priority')) for o in response.json['offers']]
        with patch.object(server, 'ADMIN_EMAILS', {'owner@example.test'}):
            self.login(email='owner@example.test')
            active = signature(self.client.get('/api/offers', base_url='https://missora.test'))
            server.app.config['GOOGLE_CLIENT_SECRET'] = ''
            with patch.object(server, 'SUPABASE_URL', ''):
                local = signature(self.client.get('/api/offers', base_url='https://missora.test'))
            self.assertEqual(active, local)
