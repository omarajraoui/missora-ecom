import os
import socket
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from src.resolver import Page, fetch_linkedin_profile, MAX_STEPS


class LinkedinSecurityTests(unittest.TestCase):
    URL = 'https://www.linkedin.com/in/alice'

    @unittest.skipUnless(shutil.which('node'), 'Node absent')
    def test_frontend_no_longer_calls_url_import_and_keeps_410_message(self):
        # The current onboarding imports PDFs/text only; no obsolete LinkedIn button.
        for path in Path('dashboard/src').rglob('*'):
            if path.suffix in ('.js', '.jsx'):
                self.assertNotIn('/api/parse-linkedin', path.read_text())
        source = Path('dashboard/src/api.js').read_text().replace(
            "import { supabase } from './supabase'",
            'const supabase = {auth: {getSession: async () => ({data: {session: null}})}}')
        source = source.replace("from './cvDraftStorage'", f"from '{Path('dashboard/src/cvDraftStorage.js').resolve().as_uri()}'")
        script = '''
import assert from 'node:assert/strict';
globalThis.localStorage = {getItem: () => ''};
const message = 'L’import par lien LinkedIn est désactivé. Importe ton CV en PDF.';
globalThis.fetch = async () => new Response(JSON.stringify({error: message}), {status: 410});
const api = await import('data:text/javascript;base64,' + Buffer.from(process.argv[1]).toString('base64'));
const response = await api.apiFetch('/api/parse-linkedin', {method: 'POST', body: '{}'});
assert.equal(response.status, 410);
assert.equal((await response.json()).error, message);
'''
        subprocess.run(['node', '--input-type=module', '-e', script, source], check=True, capture_output=True)

    def test_disabled_returns_french_410_without_network(self):
        with patch.dict(os.environ, LINKEDIN_URL_IMPORT='0'), patch('src.google_auth.enabled', return_value=False), \
             patch.object(server, 'SUPABASE_URL', ''), patch('src.resolver.http_fetch') as fetch:
            result = server.app.test_client().post('/api/parse-linkedin', json={'url': self.URL})
            self.assertEqual(result.status_code, 410)
            self.assertIn('désactivé', result.json['error'])
            self.assertIn('PDF', result.json['error'])
            fetch.assert_not_called()

    @patch('src.resolver.socket.getaddrinfo', return_value=[(socket.AF_INET, 1, 6, '', ('8.8.8.8', 443))])
    def test_strict_initial_url_validation(self, dns):
        for url in ('http://linkedin.com/in/a', 'https://evil.test/linkedin.com/in/a',
                    'https://linkedin.com.evil.test/in/a', 'https://www.linkedin.com@evil.test/in/a',
                    'https://user@linkedin.com/in/a', 'https://linkedin.com:80/in/a',
                    'https://127.0.0.1/in/a', 'https://linkedin.com/feed'):
            with self.subTest(url=url), patch('src.resolver.http_fetch') as fetch:
                self.assertRaises(ValueError, fetch_linkedin_profile, url)
                fetch.assert_not_called()

    @patch('src.resolver.socket.getaddrinfo', return_value=[(socket.AF_INET, 1, 6, '', ('8.8.8.8', 443))])
    def test_every_redirect_is_validated(self, dns):
        for target in ('https://169.254.169.254/in/a', 'https://evil.test/in/a', 'http://linkedin.com/in/a'):
            with patch('src.resolver.http_fetch', return_value=Page(302, self.URL, {'Location': target})) as fetch:
                self.assertRaises(ValueError, fetch_linkedin_profile, self.URL)
                self.assertEqual(fetch.call_count, 1)
        with patch('src.resolver.http_fetch', side_effect=[Page(302, self.URL, {'Location': '/in/b'}), Page(200, self.URL, text='ok')]) as fetch:
            self.assertEqual(fetch_linkedin_profile(self.URL).text, 'ok')
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(dns.call_count, 5)

    def test_private_dns_at_initial_and_redirect_hop(self):
        public = [(socket.AF_INET, 1, 6, '', ('8.8.8.8', 443))]
        for private in ('127.0.0.1', '10.0.0.1', '169.254.169.254', '::1'):
            internal = [(socket.AF_INET, 1, 6, '', (private, 443))]
            with patch('src.resolver.socket.getaddrinfo', return_value=internal), patch('src.resolver.http_fetch') as fetch:
                self.assertRaises(ValueError, fetch_linkedin_profile, self.URL)
                fetch.assert_not_called()
            with patch('src.resolver.socket.getaddrinfo', side_effect=[public, internal]), \
                 patch('src.resolver.http_fetch', return_value=Page(302, self.URL, {'Location': '/in/b'})) as fetch:
                self.assertRaises(ValueError, fetch_linkedin_profile, self.URL)
                self.assertEqual(fetch.call_count, 1)

    @patch('src.resolver._check_public')
    def test_loop_and_redirect_limit(self, check):
        with patch('src.resolver.http_fetch', return_value=Page(302, self.URL, {'Location': self.URL})) as fetch:
            self.assertRaises(ValueError, fetch_linkedin_profile, self.URL)
            self.assertEqual(fetch.call_count, 1)
        with patch('src.resolver.http_fetch', side_effect=[Page(302, self.URL, {'Location': f'/in/{i}'}) for i in range(MAX_STEPS)]) as fetch:
            self.assertRaises(ValueError, fetch_linkedin_profile, self.URL)
            self.assertEqual(fetch.call_count, MAX_STEPS)

    def test_opt_in_route_uses_checked_fetcher(self):
        with patch.dict(os.environ, LINKEDIN_URL_IMPORT='1'), patch('src.google_auth.enabled', return_value=False), \
             patch.object(server, 'SUPABASE_URL', ''), patch('src.resolver.fetch_linkedin_profile', side_effect=ValueError) as fetch:
            result = server.app.test_client().post('/api/parse-linkedin', json={'url': self.URL})
            self.assertEqual(result.status_code, 400)
            fetch.assert_called_once_with(self.URL)
