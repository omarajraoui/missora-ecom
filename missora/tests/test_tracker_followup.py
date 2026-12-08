import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from src import tracker


class TrackerFollowUpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = str(Path(self.tmp.name) / 'applications.db')
        env = patch.dict(os.environ, {'FOLLOW_UP_DELAY_DAYS': '3'})
        env.start()
        self.addCleanup(env.stop)

    def _generated(self):
        return tracker.add_application('Client', 'Dev', 'tech', 'out', 'https://example.invalid/a', db_path=self.db)

    def test_generation_is_not_a_send(self):
        app = tracker.get_application(self._generated(), self.db)
        self.assertEqual(app['status'], 'to_apply')
        self.assertIsNone(app['sent_at'])
        self.assertIsNone(app['follow_up_date'])

    def test_reminder_counts_from_the_real_send_date(self):
        app_id = self._generated()
        monday, friday = date(2026, 11, 2), date(2026, 11, 6)
        tracker.get_db(self.db).execute('UPDATE applications SET apply_date = ?', (monday.isoformat(),)).connection.commit()
        with patch('src.tracker.date') as fake_date:
            fake_date.today.return_value = friday
            fake_date.fromisoformat = date.fromisoformat
            app = tracker.mark_sent(app_id, friday.isoformat(), self.db)
        self.assertEqual(app['status'], 'applied')
        self.assertEqual(app['apply_date'], monday.isoformat())
        self.assertEqual(app['sent_at'], friday.isoformat())
        self.assertEqual(app['follow_up_date'], (friday + timedelta(days=3)).isoformat())

    def test_delay_is_configurable(self):
        with patch.dict(os.environ, {'FOLLOW_UP_DELAY_DAYS': '4'}):
            app = tracker.mark_sent(self._generated(), '2026-10-01', self.db)
        self.assertEqual(app['follow_up_date'], '2026-10-05')

    def test_invalid_delay_falls_back_to_default(self):
        for value in ('abc', '0', '-2'):
            with patch.dict(os.environ, {'FOLLOW_UP_DELAY_DAYS': value}):
                self.assertEqual(tracker.follow_up_delay_days(), 7)

    def test_send_is_tracked_without_any_document(self):
        app = tracker.record_sent_application('Client', 'Dev', 'https://example.invalid/b', '2026-10-01', db_path=self.db)
        self.assertEqual(app['status'], 'applied')
        self.assertIsNone(app['apply_date'])
        self.assertIsNone(app['output_dir'])
        self.assertEqual(app['follow_up_date'], '2026-10-04')

    def test_same_offer_reuses_its_card(self):
        app_id = self._generated()
        app = tracker.record_sent_application('Client', 'Dev', 'https://example.invalid/a', '2026-10-01', db_path=self.db)
        self.assertEqual(app['id'], app_id)
        self.assertEqual(len(tracker.list_applications(db_path=self.db)), 1)

    def test_offers_without_link_stay_separate(self):
        tracker.record_sent_application('A', 'Dev', '', '2026-10-01', db_path=self.db)
        tracker.record_sent_application('B', 'Dev', '', '2026-10-01', db_path=self.db)
        self.assertEqual(len(tracker.list_applications(db_path=self.db)), 2)

    def test_following_up_clears_the_reminder_and_keeps_the_send_date(self):
        app_id = tracker.record_sent_application('C', 'Dev', '', '2026-10-01', db_path=self.db)['id']
        app = tracker.update_status(app_id, 'followup', self.db)
        self.assertEqual(app['sent_at'], '2026-10-01')
        self.assertIsNone(app['follow_up_date'])
        self.assertEqual(app['followed_up_at'], date.today().isoformat())

    def test_choosing_applied_declares_a_send_today(self):
        app = tracker.update_status(self._generated(), 'applied', self.db)
        self.assertEqual(app['sent_at'], date.today().isoformat())
        self.assertEqual(app['follow_up_date'], (date.today() + timedelta(days=3)).isoformat())

    def test_back_to_applied_keeps_the_original_send_date(self):
        app_id = tracker.record_sent_application('C', 'Dev', '', '2026-10-01', db_path=self.db)['id']
        tracker.update_status(app_id, 'followup', self.db)
        app = tracker.update_status(app_id, 'applied', self.db)
        self.assertEqual(app['sent_at'], '2026-10-01')
        self.assertEqual(app['follow_up_date'], '2026-10-04')
        self.assertIsNone(app['followed_up_at'])

    def test_back_to_to_apply_forgets_the_send(self):
        app_id = tracker.record_sent_application('C', 'Dev', '', '2026-10-01', db_path=self.db)['id']
        app = tracker.update_status(app_id, 'to_apply', self.db)
        self.assertIsNone(app['sent_at'])
        self.assertIsNone(app['follow_up_date'])

    def test_correcting_the_date_keeps_a_later_stage(self):
        app_id = tracker.record_sent_application('C', 'Dev', '', '2026-10-01', db_path=self.db)['id']
        tracker.update_status(app_id, 'interview', self.db)
        app = tracker.mark_sent(app_id, '2026-10-02', self.db)
        self.assertEqual(app['status'], 'interview')
        self.assertEqual(app['sent_at'], '2026-10-02')
        self.assertIsNone(app['follow_up_date'])

    def test_rejects_invalid_or_future_dates(self):
        app_id = self._generated()
        for value in ('02/11/2026', 'hier', '2026-13-01', (date.today() + timedelta(days=2)).isoformat()):
            with self.assertRaises(ValueError):
                tracker.mark_sent(app_id, value, self.db)
        self.assertIsNone(tracker.get_application(app_id, self.db)['sent_at'])

    def test_unknown_application_is_reported(self):
        with self.assertRaises(LookupError):
            tracker.mark_sent(999, '2026-10-01', self.db)
        with self.assertRaises(LookupError):
            tracker.update_status(999, 'applied', self.db)

    def test_old_database_is_kept_with_an_unknown_send_date(self):
        conn = sqlite3.connect(self.db)
        conn.execute("""CREATE TABLE applications (id INTEGER PRIMARY KEY AUTOINCREMENT, company TEXT NOT NULL, role TEXT NOT NULL,
            track TEXT NOT NULL, status TEXT DEFAULT 'to_apply', apply_date TEXT, follow_up_date TEXT, apply_link TEXT, notes TEXT,
            output_dir TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("INSERT INTO applications (company, role, track, status, apply_date, follow_up_date, notes) VALUES ('Old', 'Dev', 'tech', 'applied', '2026-01-01', '2026-01-08', 'à garder')")
        conn.commit()
        conn.close()
        app = tracker.list_applications(db_path=self.db)[0]
        self.assertEqual((app['company'], app['status'], app['apply_date'], app['notes']), ('Old', 'applied', '2026-01-01', 'à garder'))
        self.assertIsNone(app['sent_at'])
        self.assertIsNone(app['follow_up_date'])


class ApplicationRoutesTests(unittest.TestCase):
    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        db = patch('src.tracker.DB_PATH', str(Path(self.tmp.name) / 'applications.db'))
        db.start()
        self.addCleanup(db.stop)
        auth = patch.object(server, 'SUPABASE_URL', '')
        auth.start()
        self.addCleanup(auth.stop)
        self.client = server.app.test_client()

    def test_records_a_send_from_an_offer(self):
        response = self.client.post('/api/applications/sent', json={'offer': {'title': 'Dev', 'company': 'Client', 'url': 'https://example.invalid/a'}, 'sent_at': '2026-10-01'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['application']['sent_at'], '2026-10-01')
        listed = self.client.get('/api/applications').get_json()['applications']
        self.assertEqual([item['sent_at'] for item in listed], ['2026-10-01'])

    def test_refuses_a_send_without_title_or_with_a_bad_date(self):
        self.assertEqual(self.client.post('/api/applications/sent', json={'offer': {}}).status_code, 400)
        self.assertEqual(self.client.post('/api/applications/sent', json={}).status_code, 400)
        response = self.client.post('/api/applications/sent', json={'offer': {'title': 'Dev'}, 'sent_at': 'hier'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('invalide', response.get_json()['error'])

    def test_corrects_a_date_and_reports_unknown_ids(self):
        app_id = self.client.post('/api/applications/sent', json={'offer': {'title': 'Dev'}, 'sent_at': '2026-10-01'}).get_json()['application']['id']
        self.assertEqual(self.client.patch(f'/api/applications/{app_id}/sent', json={'sent_at': '2026-10-02'}).get_json()['application']['sent_at'], '2026-10-02')
        self.assertEqual(self.client.patch('/api/applications/999/sent', json={'sent_at': '2026-10-02'}).status_code, 404)
        self.assertEqual(self.client.patch('/api/applications/999/status', json={'status': 'applied'}).status_code, 404)
