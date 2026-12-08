import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import server
from src import google_auth


class ProductionSecurityTests(unittest.TestCase):
    def setUp(self):
        previous = dict(server.app.config)
        self.addCleanup(lambda: (server.app.config.clear(), server.app.config.update(previous)))
        server.app.config.update(MISSORA_ENV='production', GOOGLE_CLIENT_ID='fixture',
                                 GOOGLE_CLIENT_SECRET='fixture', SESSION_SECRET='fixture',
                                 MISSORA_PUBLIC_URL='https://missora.test')

    def test_startup_requires_google_and_valid_origin(self):
        google_auth.validate_startup(server.app)
        for key in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'SESSION_SECRET'):
            with self.subTest(key=key), patch.dict(server.app.config, {key: ''}):
                self.assertRaises(RuntimeError, google_auth.validate_startup, server.app)
        for url in ('', 'http://missora.test', 'https://user@missora.test', 'https://:443',
                    'https://missora.test/path', 'https://missora.test?x=1',
                    'https://missora.test:bad', 'https://mis sora.test', 'https://missora.test/#x'):
            with self.subTest(url=url), patch.dict(server.app.config, MISSORA_PUBLIC_URL=url):
                self.assertRaises(ValueError, google_auth.validate_startup, server.app)

    def test_import_refuses_to_start_without_google(self):
        env = {**os.environ, 'PYTHON_DOTENV_DISABLED': '1', 'MISSORA_ENV': 'production',
               'GOOGLE_CLIENT_ID': '', 'GOOGLE_CLIENT_SECRET': '', 'SESSION_SECRET': ''}
        result = subprocess.run([sys.executable, '-c', 'import server'], env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'Google obligatoire', result.stderr)

    def test_production_never_falls_back_even_if_settings_change(self):
        with patch.object(server, 'SUPABASE_URL', ''), patch.dict(server.app.config, GOOGLE_CLIENT_ID=''):
            for headers in ({}, {'X-Workspace': 'a' * 32}):
                self.assertEqual(server.app.test_client().get('/api/profile', headers=headers).status_code, 503)

    def test_development_preserves_local_and_workspace(self):
        with patch.object(server, 'SUPABASE_URL', ''), patch.dict(server.app.config, MISSORA_ENV='development', GOOGLE_CLIENT_ID=''):
            client = server.app.test_client()
            for headers, uid in (({}, 'local'), ({'X-Workspace': 'a' * 32}, 'ws-' + 'a' * 32)):
                with server.app.test_request_context(headers=headers):
                    from flask import g
                    self.assertEqual(server.require_auth(lambda: g.user_id)(), uid)
