import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from src.scan_state import ScanBusy, ScanStateStore


class ScanStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = ScanStateStore()

    def test_success_survives_a_restart_and_has_no_internal_identity(self):
        job = self.store.start(self.root)
        self.assertTrue(self.store.read(self.root)['running'])
        result = {'total': 207, 'new': 3, 'message': 'Done'}
        self.assertTrue(self.store.finish(self.root, job['job_id'], result))
        recovered = ScanStateStore().read(self.root)
        self.assertEqual(recovered['last_result'], result)
        self.assertEqual(recovered['outcome'], 'succeeded')
        self.assertTrue(recovered['finished_at'])
        self.assertNotIn('_instance', recovered)
        self.assertEqual((self.root / '.scan_state.json').stat().st_mode & 0o777, 0o600)

    def test_restart_marks_running_job_interrupted_without_touching_offers(self):
        offers = self.root / 'scan_results.json'
        offers.write_text('{"offers":[{"title":"Previous result"}]}')
        before = offers.read_bytes()
        job = self.store.start(self.root)
        recovered = ScanStateStore().read(self.root)
        self.assertFalse(recovered['running'])
        self.assertEqual(recovered['outcome'], 'interrupted')
        self.assertEqual(recovered['job_id'], job['job_id'])
        self.assertIn('redémarrage', recovered['error'])
        self.assertEqual(offers.read_bytes(), before)

    def test_double_start_and_stale_completion_cannot_replace_current_job(self):
        first = self.store.start(self.root)
        with self.assertRaises(ScanBusy):
            self.store.start(self.root)
        self.store.finish(self.root, first['job_id'], error='Failed')
        second = self.store.start(self.root)
        self.assertFalse(self.store.finish(self.root, first['job_id'], {'total': 999}))
        self.assertEqual(self.store.read(self.root)['job_id'], second['job_id'])
        self.assertTrue(self.store.read(self.root)['running'])

    def test_workspaces_are_independent(self):
        self.store.start(self.root / 'alice')
        bob = self.store.read(self.root / 'bob')
        self.assertFalse(bob['running'])
        self.assertIsNone(bob['last_result'])

    def test_invalid_state_is_explicit_and_retry_is_possible(self):
        for content in ('{', '[]', '{"running":"yes"}'):
            (self.root / '.scan_state.json').write_text(content)
            state = self.store.read(self.root)
            self.assertFalse(state['running'])
            self.assertIn('illisible', state['error'])
            self.store.start(self.root)

    def test_failed_atomic_write_preserves_previous_state(self):
        job = self.store.start(self.root)
        before = (self.root / '.scan_state.json').read_bytes()
        with patch('src.scan_state.os.replace', side_effect=OSError('disk unavailable')):
            with self.assertRaises(OSError):
                self.store.finish(self.root, job['job_id'], {'total': 1})
        self.assertEqual((self.root / '.scan_state.json').read_bytes(), before)
        self.assertEqual([path.name for path in self.root.iterdir()], ['.scan_state.json'])


class ImmediateThread:
    def __init__(self, target, **kwargs):
        self.target = target

    def start(self):
        self.target()


class ScanApiTests(unittest.TestCase):
    def setUp(self):
        import server
        self.server = server
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'data'
        config = dict(server.app.config)
        self.addCleanup(lambda: (server.app.config.clear(), server.app.config.update(config)))
        server.app.config.update(TESTING=True, DATA_ROOT=str(self.root),
                                 GOOGLE_CLIENT_ID='', GOOGLE_CLIENT_SECRET='', SESSION_SECRET='', MISSORA_ENV='')
        for target, value in (('SUPABASE_URL', ''), ('_scan_store', ScanStateStore()), ('_scan_lock', threading.Lock())):
            patcher = patch.object(server, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch('server.threading.Thread', ImmediateThread)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = server.app.test_client()

    def status(self):
        response = self.client.get('/api/scan/status')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        return response.json

    def fake_scan(self, *args, **kwargs):
        self.assertTrue(kwargs['check'])
        target = Path(kwargs['env']['SCAN_OUTPUT_PATH'])
        self.assertEqual(target.parent, self.root)
        target.write_text(json.dumps({'offers': [{'url': 'https://example.test/new'}]}))
        return subprocess.CompletedProcess(args, 0)

    def test_success_is_durable_and_owner_environment_is_isolated(self):
        with patch.dict(os.environ, USER_PREFS_PATH='/another/workspace/preferences.json'), \
             patch('server.subprocess.run', side_effect=self.fake_scan) as run:
            response = self.client.post('/api/scan', json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['status'], 'started')
        self.assertNotIn('USER_PREFS_PATH', run.call_args.kwargs['env'])
        state = self.status()
        self.assertEqual(state['outcome'], 'succeeded')
        self.assertEqual(state['last_result']['new'], 1)
        self.assertIn('avant filtrage', state['last_result']['message'])
        self.server._scan_store = ScanStateStore()
        self.assertEqual(self.status()['last_result'], state['last_result'])

    def test_process_failure_or_timeout_does_not_report_old_results_as_success(self):
        for failure in (subprocess.CalledProcessError(1, ['scan_jobs.py']), subprocess.TimeoutExpired(['scan_jobs.py'], 480)):
            self.root.mkdir(exist_ok=True)
            target = self.root / 'scan_results.json'
            target.write_text('{"offers":[{"url":"https://example.test/old"}]}')
            before = target.read_bytes()
            with patch('server.subprocess.run', side_effect=failure):
                self.client.post('/api/scan', json={})
            state = self.status()
            self.assertFalse(state['running'])
            self.assertEqual(state['outcome'], 'failed')
            self.assertIsNone(state['last_result'])
            self.assertTrue(state['error'])
            self.assertEqual(target.read_bytes(), before)
            self.assertFalse(self.server._scan_lock.locked())

    def test_zero_exit_without_new_results_is_a_failure(self):
        self.root.mkdir()
        (self.root / 'scan_results.json').write_text('{"offers":[]}')
        with patch('server.subprocess.run', return_value=subprocess.CompletedProcess([], 0)):
            self.client.post('/api/scan', json={})
        self.assertEqual(self.status()['outcome'], 'failed')

    def test_same_scan_is_reused_and_other_scan_is_refused(self):
        job = self.server._scan_store.start(self.root)
        with patch('server.subprocess.run') as run:
            response = self.client.post('/api/scan', json={})
        self.assertEqual(response.json, {'status': 'already_running', 'job_id': job['job_id']})
        run.assert_not_called()
        self.server._scan_store.finish(self.root, job['job_id'], {'total': 0})
        with self.server._scan_lock:
            self.assertEqual(self.client.post('/api/scan', json={}).status_code, 409)

    def test_thread_start_failure_releases_slot_and_records_failure(self):
        with patch('server.threading.Thread.start', side_effect=RuntimeError('thread unavailable')):
            self.assertEqual(self.client.post('/api/scan', json={}).status_code, 503)
        self.assertEqual(self.status()['outcome'], 'failed')
        self.assertFalse(self.server._scan_lock.locked())

    def test_start_storage_failure_releases_slot_without_launching(self):
        with patch.object(self.server._scan_store, 'start', side_effect=OSError('disk unavailable')), \
             patch('server.subprocess.run') as run:
            self.assertEqual(self.client.post('/api/scan', json={}).status_code, 503)
        run.assert_not_called()
        self.assertFalse(self.server._scan_lock.locked())

    def test_technician_scan_also_checks_process_exit(self):
        with patch('server.subprocess.run', side_effect=subprocess.CalledProcessError(1, ['scan_jobs.py'])):
            self.assertEqual(self.client.post('/api/scan/technicien', json={}).status_code, 200)
        self.assertEqual(self.status()['outcome'], 'failed')


if __name__ == '__main__':
    unittest.main()
