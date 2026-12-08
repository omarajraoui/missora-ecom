import io
import json
from pathlib import Path
import threading
import zipfile
from urllib.parse import quote
from unittest.mock import patch

import unittest
from test_google_auth import AuthFixture
import server
from src import google_auth


class TenantIsolationTests(AuthFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob = server.app.test_client(), server.app.test_client()
        self.login(self.alice, sub='a')
        self.login(self.bob, email='bob@example.test', sub='b')
        self.a, self.b = self.info(self.alice), self.info(self.bob)
        self.root = Path(self.tmp.name) / 'data'
        self.aroot, self.broot = (self.root / 'users' / item['user']['id'] for item in (self.a, self.b))
        for base, marker in ((self.aroot, 'ALICE'), (self.broot, 'BOB')):
            base.mkdir(parents=True, exist_ok=True)
            (base / 'truth.json').write_text(json.dumps({'profile': {'name': marker}, 'experiences': [], 'skills': {}}))
            (base / 'preferences.json').write_text('{}')
            (base / 'output').mkdir()
            (base / 'output' / 'cv.pdf').write_bytes(b'%PDF-' + marker.encode())
        self.addCleanup(server._batch_states.clear)

    def call(self, client, method, path, data=None):
        return client.open(path, method=method, json=data, base_url='https://missora.test', headers={'X-CSRF-Token': self.info(client)['csrf'], 'X-Workspace': 'f' * 32})

    def test_rejected_offers_are_private(self):
        (self.aroot / 'scan_rejected.json').write_text(json.dumps({'offers': [{'title': 'ALICE', 'url': 'https://a.test/1', 'reason': 'x'}]}))
        self.assertEqual(self.call(self.alice, 'GET', '/api/offers/rejected').json['offers'][0]['title'], 'ALICE')
        other = self.call(self.bob, 'GET', '/api/offers/rejected').json
        self.assertEqual(other['offers'], [])
        self.assertFalse(other['logged'])

    def test_truth_profiles_preferences_and_templates_are_private(self):
        self.assertEqual(self.call(self.alice, 'GET', '/api/profile/truth').json['profile']['name'], 'ALICE')
        result = self.call(self.alice, 'POST', '/api/profiles', {'profile_name': '../../bob', 'truth': {'profile': {'name': 'ALICE'}, 'experiences': []}})
        self.assertEqual(result.status_code, 200)
        profile_id = result.json['id']
        self.assertEqual(self.call(self.bob, 'GET', '/api/profiles/' + profile_id).status_code, 404)
        self.assertEqual(self.call(self.bob, 'PATCH', '/api/profiles/' + profile_id, {'name': 'stolen'}).status_code, 404)
        self.call(self.alice, 'PUT', '/api/profile/preferences', {'cities': ['Alice City']})
        self.assertNotIn('Alice City', self.call(self.bob, 'GET', '/api/profile/preferences').text)
        self.assertEqual(self.call(self.alice, 'PUT', '/api/templates', {'cv_custom': 'ALICE private template', 'cv_active': 'custom'}).status_code, 200)
        self.assertNotIn('ALICE private template', self.call(self.bob, 'GET', '/api/templates').text)
        self.assertIn('ALICE private template', self.call(self.alice, 'GET', '/api/templates').text)
        self.assertEqual(json.loads((self.broot / 'truth.json').read_text())['profile']['name'], 'BOB')

    def test_download_traversal_and_symlink_and_recompile(self):
        target = self.broot / 'output' / 'cv.pdf'
        self.assertEqual(self.call(self.alice, 'GET', '/api/download/' + str(target).lstrip('/')).status_code, 404)
        relative = Path('data/users') / self.b['user']['id'] / 'output/cv.pdf'
        self.assertEqual(self.call(self.alice, 'GET', '/api/download/' + str(relative)).status_code, 404)
        (self.aroot / 'output' / 'link.pdf').symlink_to(target)
        self.assertEqual(self.call(self.alice, 'GET', '/api/download/' + str(self.aroot / 'output/link.pdf').lstrip('/')).status_code, 404)
        self.assertEqual(self.call(self.alice, 'POST', '/api/recompile', {'output_dir': str(target.parent), 'inspo': {'x': 1}}).status_code, 403)
        # Relative and absolute paths are both supported, but only inside the owner's output.
        own = self.call(self.alice, 'GET', '/api/download/' + str(self.aroot / 'output/cv.pdf').lstrip('/'))
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.data, b'%PDF-ALICE')
        own.close()
        self.assertEqual(self.call(self.alice, 'GET', '/api/download/' + str(self.aroot / 'truth.json').lstrip('/')).status_code, 404)

    def test_message_drafts_and_applications_are_private(self):
        from src.application_message import get_message
        with patch('src.application_message.get_message', side_effect=lambda *args, **kwargs: get_message(*args, **kwargs, use_llm=False)):
            offer = {'title': 'Comptable', 'url': 'https://example.test/1'}
            self.call(self.alice, 'PUT', '/api/application-message', {'offer': offer, 'message': 'ALICE private message'})
            response = self.call(self.bob, 'POST', '/api/application-message', {'offer': offer})
            self.assertNotIn('ALICE private message', response.text)
        created = self.call(self.alice, 'POST', '/api/applications/sent', {'offer': {'title': 'ALICE private job', 'company': 'Test', 'url': 'https://example.test/1'}, 'sent_at': '2026-11-05'})
        self.assertEqual(created.status_code, 200)
        app_id = created.json['application']['id']
        self.assertEqual(self.call(self.bob, 'PATCH', f'/api/applications/{app_id}/status', {'status': 'rejected'}).status_code, 404)
        own = self.call(self.alice, 'GET', '/api/applications').json['applications']
        self.assertEqual(own[0]['status'], 'applied')
        self.assertNotIn('ALICE private job', self.call(self.bob, 'GET', '/api/applications').text)

    def test_scan_and_batch_state_do_not_leak(self):
        uid = self.a['user']['id']
        job = server._scan_store.start(self.aroot)
        server._scan_store.finish(self.aroot, job['job_id'], {'message': 'ALICE result'}, 'ALICE secret')
        self.assertIn('ALICE', self.call(self.alice, 'GET', '/api/scan/status').text)
        server._batch_states[uid] = {'running': True, 'results': ['ALICE draft']}
        self.assertNotIn('ALICE', self.call(self.bob, 'GET', '/api/scan/status').text)
        self.assertNotIn('ALICE', self.call(self.bob, 'GET', '/api/batch-generate/status').text)
        self.assertEqual(self.call(self.bob, 'GET', '/api/offers/technicien').status_code, 403)
        self.assertEqual(self.call(self.bob, 'POST', '/api/scan/technicien', {}).status_code, 403)

    def test_export_and_delete_only_own_data_and_revoke_all_sessions(self):
        response = self.call(self.alice, 'GET', '/api/account/export')
        with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
            content = b' '.join(archive.read(name) for name in archive.namelist())
        self.assertIn(b'ALICE', content)
        self.assertNotIn(b'BOB', content)
        self.assertNotIn(b'sessions.sqlite', content)
        self.assertEqual(self.call(self.alice, 'DELETE', '/api/account', {'confirmation': 'SUPPRIMER'}).status_code, 200)
        self.assertFalse(self.aroot.exists())
        self.assertTrue(self.broot.exists())
        self.assertIsNone(self.info(self.alice)['user'])
        self.assertEqual(self.call(self.bob, 'GET', '/api/profile/truth').json['profile']['name'], 'BOB')

    def test_search_preferences_never_write_cv_facts(self):
        before = (self.aroot / 'truth.json').read_bytes()
        response = self.call(self.alice, 'PUT', '/api/profile/search', {'roles': ['Comptable'], 'contract_types': ['cdi'], 'mastered': ['Invented search-only skill'], 'cities': ['Lyon'], 'min_annual_salary': 40000})
        self.assertEqual(response.status_code, 200)
        self.assertEqual((self.aroot / 'truth.json').read_bytes(), before)
        self.assertNotIn('Invented search-only skill', self.call(self.bob, 'GET', '/api/profile/search').text)

    def test_scan_worker_receives_only_own_paths_without_running_scrapers(self):
        # Execute the real worker, replacing only the process that would perform network I/O.
        import subprocess
        class Immediate:
            def __init__(self, target, **kwargs): self.target = target
            def start(self): self.target()
        def fake_run(*args, **kwargs):
            env = kwargs['env']
            target = Path(env['SCAN_OUTPUT_PATH'])
            self.assertTrue(target.is_relative_to(self.aroot))
            self.assertTrue(Path(env['USER_PREFS_PATH']).is_relative_to(self.aroot))
            target.write_text('{"offers":[]}')
            return subprocess.CompletedProcess(args, 0)
        with patch('server.threading.Thread', Immediate), patch('server.subprocess.run', side_effect=fake_run):
            self.assertEqual(self.call(self.alice, 'POST', '/api/scan', {}).status_code, 200)
        self.assertFalse((self.broot / 'scan_results.json').exists())
        self.assertIsNone(self.call(self.bob, 'GET', '/api/scan/status').json['last_result'])

    def test_tex_cannot_read_other_tenant_files(self):
        from src.compiler import _run_pdflatex
        directory = self.aroot / 'output'
        source = directory / 'attack.tex'
        for target in (str(self.broot / 'truth.json'), '../../' + self.b['user']['id'] + '/truth.json'):
            source.write_text('\\documentclass{article}\\begin{document}\\input{' + target + '}\\end{document}')
            with self.assertRaises(RuntimeError):
                _run_pdflatex(str(source), str(directory))
