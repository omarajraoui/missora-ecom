import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

import server
from test_google_auth import AuthFixture


class OwnerRoleTests(AuthFixture, unittest.TestCase):
    def test_two_admins_have_distinct_workspaces(self):
        root = Path(server.app.config['DATA_ROOT'])
        root.mkdir()
        (root / 'truth.json').write_text(json.dumps({'profile': {'name': 'Historical owner'}, 'experiences': []}))
        with patch.object(server, 'ADMIN_EMAILS', {'owner@example.test', 'second@example.test'}), \
             patch.dict(server.app.config, MISSORA_OWNER_EMAIL='owner@example.test'):
            self.login(email='owner@example.test', sub='owner')
            self.assertEqual(self.info()['user']['id'], 'local')
            other = server.app.test_client()
            self.login(other, email='second@example.test', sub='second')
            second_info = self.info(other)
            self.assertTrue(second_info['user']['is_admin'])
            self.assertNotEqual(second_info['user']['id'], 'local')
            profile = other.get('/api/profile', base_url='https://missora.test').json
            self.assertTrue(profile['is_admin'])
            tenant = root / 'users' / profile['user_id']
            (tenant / 'truth.json').write_text(json.dumps({'profile': {}, 'experiences': []}))
            (tenant / 'scan_results.json').write_text(json.dumps({'offers': []}))
            with patch('src.generator.load_truth', return_value={}) as load:
                self.assertEqual(other.get('/api/offers', base_url='https://missora.test').status_code, 200)
                load.assert_called_with(str(tenant))
            (root / 'scan_technicien.json').write_text(json.dumps({'offers': [{'id': 'owner-only'}]}))
            self.assertEqual(other.get('/api/offers/technicien', base_url='https://missora.test').json['offers'], [])
            self.assertFalse(profile['onboarding_complete'])
            self.assertFalse(profile['has_real_cv'])
            self.assertNotIn('Historical owner', str(other.get('/api/profile/truth', base_url='https://missora.test').json))
            result = other.post('/api/scan', json={}, headers={'X-CSRF-Token': second_info['csrf']}, base_url='https://missora.test')
            self.assertEqual(result.status_code, 400)
            self.assertIn('Historical owner', (root / 'truth.json').read_text())

    def test_owner_need_not_have_admin_role_and_must_be_verified(self):
        with patch.object(server, 'ADMIN_EMAILS', set()), patch.dict(server.app.config, MISSORA_OWNER_EMAIL='owner@example.test'):
            self.login(email='owner@example.test', changes={'email_verified': False})
            self.assertIsNone(self.info()['user'])
            self.login(email='owner@example.test')
            self.assertEqual(self.info()['user']['id'], 'local')
            self.assertFalse(self.info()['user']['is_admin'])

    def test_legacy_mapping_and_anonymous_startup_warning(self):
        with patch.object(server, 'ADMIN_EMAILS', {'first@example.test', 'second@example.test'}), patch.dict(server.app.config, MISSORA_OWNER_EMAIL=''), server.app.app_context():
            for email in server.ADMIN_EMAILS:
                self.assertTrue(server.app.config['AUTH_OWNER_CHECK'](email))
        env = {**os.environ, 'PYTHON_DOTENV_DISABLED': '1', 'MISSORA_ENV': 'development',
               'MISSORA_OWNER_EMAIL': '', 'ADMIN_EMAILS': 'private@example.test'}
        result = subprocess.run([sys.executable, '-c', 'import server'], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('MISSORA_OWNER_EMAIL absent', result.stderr)
        self.assertNotIn('private@example.test', result.stderr)
