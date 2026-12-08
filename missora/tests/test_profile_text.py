import copy
import json
import shutil
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import server
from src.profile_text import apply_text_operations, save_profile_text, truth_revision
from test_google_auth import AuthFixture


def fixture():
    return {
        'profile': {'name': 'Test', 'phone': '0102030405', 'email': 'test@example.test',
                    'location': 'Paris', 'linkedin': 'linkedin.com/in/test', 'current_title': 'Titre profil',
                    'languages': [{'lang': 'Français', 'level': 'Courant'}]},
        'experiences': [
            {'id': 'second', 'company': 'Second', 'titles': {'tech': 'Poste 2'},
             'bullets_pool': {'tech': ['Autre fait']}},
            {'id': 'first', 'company': 'Premier', 'titles': {'tech': 'Poste'},
             'date_start': '2024', 'date_end': '2026', 'location': 'Paris',
             'bullets_pool': {'tech': ['Fait A', 'Fait B', 'Fait C'],
                              'consulting': ['Fait A', 'Conseil distinct', 'Fait B', 'Fait A', 'Fait C']}},
        ],
        'education': [{'id': 'school', 'school': 'École', 'school_short': 'E', 'degree': 'Diplôme'}],
        'skills': {'tech': {'Langages': 'Java, Python', 'Web': ['React', 'CSS']}},
        'summaries': {'tech': 'Résumé technique'},
        'document_preferences': {
            'fr_header': {'title': 'Titre général', 'summary': 'Résumé général'},
            'fr_header_by_focus': {'react': {'title': 'Titre React', 'summary': 'Résumé React'},
                                   'java': {'title': 'Titre Java', 'summary': 'Résumé Java'}},
        },
    }


def operation(path, value=None, op='set'):
    return {'op': op, 'path': path, **({'value': value} if op != 'delete' else {})}


class ProfileTextTest(unittest.TestCase):
    def setUp(self):
        self.truth = fixture()
        self.bullets = ['experiences', 'first', 'bullets']

    def apply(self, *operations):
        return apply_text_operations(self.truth, list(operations))

    def test_set_uses_identifiers_and_does_not_mutate_input(self):
        original = copy.deepcopy(self.truth)
        result = self.apply(operation(['experiences', 'first', 'company'], '  Nouvelle\n entreprise  '),
                            operation(['experiences', 'first', 'title'], 'Ingénieur'),
                            operation(['education', 'school', 'degree'], 'Master'))
        self.assertEqual(result['experiences'][1]['company'], 'Nouvelle entreprise')
        self.assertEqual(result['experiences'][1]['titles']['tech'], 'Ingénieur')
        self.assertEqual(result['education'][0]['degree'], 'Master')
        self.assertEqual(result['experiences'][0], self.truth['experiences'][0])
        self.assertEqual(self.truth, original)

    def test_all_visible_scalar_fields(self):
        paths = [['profile', field] for field in ['name', 'phone', 'email', 'location', 'linkedin']]
        paths += [['experiences', 'first', field] for field in ['company', 'title', 'location', 'date_start', 'date_end']]
        paths += [['education', 'school', field] for field in ['school', 'school_short', 'degree', 'location', 'date_start', 'date_end']]
        paths += [['languages', 0, field] for field in ['lang', 'level']]
        for path in paths:
            with self.subTest(path=path):
                self.apply(operation(path, 'Texte modifié'))

    def test_set_updates_every_exact_consulting_duplicate(self):
        result = self.apply(operation(self.bullets + [0], 'Fait révisé'))
        pool = result['experiences'][1]['bullets_pool']
        self.assertEqual(pool['tech'], ['Fait révisé', 'Fait B', 'Fait C'])
        self.assertEqual(pool['consulting'], ['Fait révisé', 'Conseil distinct', 'Fait B', 'Fait révisé', 'Fait C'])
        self.assertNotIn('consulting', self.apply(operation(['experiences', 'second', 'bullets', 0], 'Autre'))['experiences'][0]['bullets_pool'])

    def test_insert_and_boundary_insert(self):
        result = self.apply(operation(self.bullets + [1], 'Nouveau fait', 'insert'),
                            operation(self.bullets + [4], 'Dernier fait', 'insert'))
        self.assertEqual(result['experiences'][1]['bullets_pool']['tech'], ['Fait A', 'Nouveau fait', 'Fait B', 'Fait C', 'Dernier fait'])
        self.assertEqual(result['experiences'][1]['bullets_pool']['consulting'], self.truth['experiences'][1]['bullets_pool']['consulting'])

    def test_delete_and_exact_consulting_matches(self):
        result = self.apply(operation(self.bullets + [0], op='delete'))
        self.assertEqual(result['experiences'][1]['bullets_pool']['tech'], ['Fait B', 'Fait C'])
        self.assertEqual(result['experiences'][1]['bullets_pool']['consulting'], ['Conseil distinct', 'Fait B', 'Fait C'])

    def test_cannot_empty_an_experience_even_in_a_batch(self):
        with self.assertRaisesRegex(ValueError, 'au moins une'):
            self.apply(*(operation(self.bullets + [0], op='delete') for _ in range(3)))
        self.assertEqual(len(self.truth['experiences'][1]['bullets_pool']['tech']), 3)

    def test_move_both_directions_and_consulting_matches(self):
        result = self.apply(operation(self.bullets + [0], 2, 'move'))
        self.assertEqual(result['experiences'][1]['bullets_pool']['tech'], ['Fait B', 'Fait C', 'Fait A'])
        self.assertEqual(result['experiences'][1]['bullets_pool']['consulting'], ['Conseil distinct', 'Fait B', 'Fait C', 'Fait A', 'Fait A'])
        reverse = self.apply(operation(self.bullets + [2], 0, 'move'))
        self.assertEqual(reverse['experiences'][1]['bullets_pool']['tech'], ['Fait C', 'Fait A', 'Fait B'])
        self.assertEqual(reverse['experiences'][1]['bullets_pool']['consulting'][0], 'Fait C')

    def test_versions_and_actual_fallback_sources(self):
        for focus in ('react', 'java', 'general'):
            for field in ('title', 'summary'):
                with self.subTest(focus=focus, field=field):
                    result = self.apply(operation([field, focus], 'Modifié'))
                    prefs = result['document_preferences']
                    header = prefs['fr_header'] if focus == 'general' else prefs['fr_header_by_focus'][focus]
                    self.assertEqual(header[field], 'Modifié')
        self.truth['document_preferences']['fr_header_by_focus']['react'] = {}
        result = self.apply(operation(['summary', 'react'], 'Résumé de secours'))
        self.assertEqual(result['document_preferences']['fr_header']['summary'], 'Résumé de secours')
        del self.truth['document_preferences']['fr_header']
        result = self.apply(operation(['summary', 'react'], 'Résumé tech'), operation(['title', 'general'], 'Titre du profil'))
        self.assertEqual(result['summaries']['tech'], 'Résumé tech')
        self.assertEqual(result['profile']['current_title'], 'Titre du profil')

    def test_skill_rename_preserves_order_and_following_edits(self):
        result = self.apply(operation(['skills', 'Langages', 'category'], 'Backend'),
                            operation(['skills', 'Backend'], 'Java, SQL'),
                            operation(['skills', 'Web'], 'React'))
        self.assertEqual(list(result['skills']['tech']), ['Backend', 'Web'])
        self.assertEqual(result['skills']['tech']['Backend'], 'Java, SQL')
        self.assertEqual(result['skills']['tech']['Web'], 'React')
        with self.assertRaises(ValueError):
            self.apply(operation(['skills', 'Langages', 'category'], 'Web'))

    def test_whitelist_rejects_unknown_and_position_based_record_paths(self):
        paths = [['experiences', 1, 'company'], ['education', 0, 'degree'], ['experiences', 'missing', 'company'],
                 ['experiences', 'first', 'stack'], ['experiences', 'first', 'bullets_pool', 'tech'],
                 ['profile', 'addresses'], ['profile', '__proto__'], ['skills', 'missing'], ['skills', 'Web', 'unexpected'],
                 ['summary', 'python'], ['title', 'consulting'], ['document_preferences', 'fr_header'],
                 ['../../truth.json'], [], [None], [['profile']], ['languages', True, 'lang'], ['languages', 0, 'secret']]
        for path in paths:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.apply(operation(path, 'Texte'))
        for action in ('insert', 'delete', 'move', 'unknown'):
            with self.subTest(op=action), self.assertRaises(ValueError):
                self.apply(operation(['profile', 'phone'], 'Texte', action))

    def test_validation_and_printable_normalized_spaces(self):
        for value in ('', '   ', '<b>HTML</b>', 'Texte\x00', 'Texte\u200b', 12, {}, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.apply(operation(self.bullets + [0], value))
        result = self.apply(operation(self.bullets + [0], '  Écriture\tpropre\n\n et\u00a0simple  '))
        self.assertEqual(result['experiences'][1]['bullets_pool']['tech'][0], 'Écriture propre et simple')
        cases = [(self.bullets + [0], 300), (['title', 'react'], 120), (['summary', 'java'], 600),
                 (['profile', 'phone'], 120), (['skills', 'Langages', 'category'], 60),
                 (['skills', 'Langages'], 600), (['languages', 0, 'level'], 60)]
        for path, limit in cases:
            with self.subTest(path=path):
                self.apply(operation(path, 'x' * limit))
                with self.assertRaises(ValueError):
                    self.apply(operation(path, 'x' * (limit + 1)))

    def test_invalid_operations_and_indexes(self):
        for operations in (None, {}, [], [None], [{'op': {}, 'path': []}], [operation(self.bullets + [-1], 'x')],
                           [operation(self.bullets + [True], 'x')], [operation(self.bullets + [10], 'x', 'insert')],
                           [operation(self.bullets + [0], '2', 'move')], [operation(self.bullets + [0], 3, 'move')],
                           [dict(operation(['profile', 'phone'], 'x'), extra='bad')], [operation(['profile', 'phone'], 'x')] * 501):
            with self.subTest(operations=str(operations)[:80]), self.assertRaises(ValueError):
                apply_text_operations(self.truth, operations)


class ProfileTextIntegrationTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is needed for dashboard draft replay')
    def test_dashboard_draft_sequence_matches_the_server_visible_facts(self):
        truth = fixture()
        operations = [operation(['summary', 'react'], 'Résumé révisé'),
                      operation(['title', 'java'], 'Titre Java révisé'),
                      operation(['skills', 'Langages', 'category'], 'Backend'),
                      operation(['skills', 'Backend'], 'Java, Python, SQL'),
                      operation(['experiences', 'first', 'bullets', 0], 'Fait corrigé'),
                      operation(['experiences', 'first', 'bullets', 1], 'Nouveau fait', 'insert'),
                      operation(['experiences', 'first', 'bullets', 3], 0, 'move'),
                      operation(['experiences', 'first', 'bullets', 2], op='delete'),
                      operation(['education', 'school', 'school_short'], 'École révisée'),
                      operation(['languages', 0, 'level'], 'Bilingue'),
                      operation(['profile', 'location'], 'Lyon')]
        module = (Path(__file__).resolve().parent.parent / 'dashboard/src/cvText.js').as_uri()
        script = """import { applyTextOperation } from MODULE;
import fs from 'node:fs';
const { truth, operations } = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(operations.reduce(applyTextOperation, truth)));
""".replace('MODULE', json.dumps(module))
        result = subprocess.run(['node', '--input-type=module', '-e', script], input=json.dumps({'truth': truth, 'operations': operations}),
                                capture_output=True, text=True, check=True)
        client = json.loads(result.stdout)
        expected = apply_text_operations(truth, operations)
        for item in (client, expected):
            for exp in item['experiences']:
                exp['bullets_pool'].pop('consulting', None)
        self.assertEqual(client, expected)
        # Missing focused versions edit the general source that is actually shown.
        del truth['document_preferences']
        operations = [operation(['title', 'react'], 'Titre de secours'), operation(['summary', 'java'], 'Résumé de secours')]
        result = subprocess.run(['node', '--input-type=module', '-e', script], input=json.dumps({'truth': truth, 'operations': operations}),
                                capture_output=True, text=True, check=True)
        expected = apply_text_operations(truth, operations)
        self.assertEqual(json.loads(result.stdout), expected)

    @unittest.skipUnless(shutil.which('pdflatex'), 'pdflatex is needed for editable text integration')
    def test_free_text_dates_locations_languages_and_contacts_compile_as_text(self):
        from src.compiler import compile_cv
        from src.cv_layout import layout_template
        truth = fixture()
        for exp in truth['experiences']:
            exp.update(date_start='2024', date_end='2026', location='Paris')
        truth['education'][0].update(date_start='2020', date_end='2023', location='Paris')
        truth['skills']['tech']['Web'] = 'React, CSS'
        raw = r'R&D_100% \input{absent}'
        paths = [['profile', field] for field in ('name', 'phone', 'email', 'linkedin', 'location')]
        paths += [['experiences', 'first', field] for field in ('date_start', 'date_end', 'location')]
        paths += [['education', 'school', field] for field in ('date_start', 'date_end', 'location')]
        paths += [['languages', 0, field] for field in ('lang', 'level')]
        truth = apply_text_operations(truth, [operation(path, raw) for path in paths])
        with tempfile.TemporaryDirectory() as folder:
            templates = Path(folder) / 'templates'
            templates.mkdir()
            (templates / 'cv_master.tex').write_text(layout_template({'photo': 'none'}))
            output = Path(folder) / 'output'
            pdf = Path(compile_cv(truth, {'track': 'tech', 'language': 'fr', 'keywords': [], 'title_suggestion': ''},
                                  {'experiences': []}, str(output), templates_dir=str(templates)))
            self.assertTrue(pdf.read_bytes().startswith(b'%PDF-'))
            tex = pdf.with_suffix('.tex').read_text()
            self.assertNotIn(r'\input{absent}', tex)
            self.assertIn(r'R\&D\_100\%', tex)


class ProfileTextApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / 'truth.json'
        self.path.write_text(json.dumps(fixture()), encoding='utf-8')
        self.original = self.path.read_bytes()
        self.client = server.app.test_client()
        for target, value in [('server._user_dir', str(self.root)), ('server.SUPABASE_URL', ''), ('server.google_auth.enabled', False)]:
            mocked = patch(target, return_value=value) if target.endswith(('_user_dir', '.enabled')) else patch(target, value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_patch_returns_truth_etag_and_timestamped_backup(self):
        before = self.client.get('/api/profile/truth')
        response = self.client.patch('/api/profile/truth/text', json={'operations': [operation(['profile', 'phone'], 'Nouvelle coordonnée')]}, headers={'If-Match': before.headers['ETag']})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['profile']['phone'], 'Nouvelle coordonnée')
        self.assertNotEqual(response.headers['ETag'], before.headers['ETag'])
        self.assertEqual(json.loads(self.path.read_text()), response.json)
        backups = list((self.root / 'backups').glob('truth-*.json'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), self.original)
        self.assertEqual(list(self.root.glob('.truth-*')), [])
        self.assertEqual(self.client.patch('/api/profile/truth/text', json=[operation(['profile', 'phone'], 'Encore')]).status_code, 200)
        self.assertEqual(len(list((self.root / 'backups').glob('truth-*.json'))), 2)

    def test_invalid_batch_does_not_write_or_backup(self):
        for payload in ({'profile': {}}, {'operations': []}, {'operations': [operation(['profile', 'phone'], 'x'), operation(['profile', 'unknown'], 'x')]},
                        {'operations': [operation(['profile', 'phone'], 'x')], 'truth': fixture()}):
            with self.subTest(payload=payload):
                self.assertEqual(self.client.patch('/api/profile/truth/text', json=payload).status_code, 400)
                self.assertEqual(self.path.read_bytes(), self.original)
                self.assertFalse((self.root / 'backups').exists())

    def test_pdf_preview_uses_the_selected_header_version(self):
        from pypdf import PdfWriter
        pdf = self.root / 'preview.pdf'
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with pdf.open('wb') as output:
            writer.write(output)
        for focus, keywords, title in [('react', ['react'], 'Titre React'), ('java', ['java'], 'Titre Java'), ('general', [], 'Titre général')]:
            with self.subTest(focus=focus), patch('server._templates_dir', return_value=str(self.root)), \
                    patch('src.compiler.compile_cv', return_value=str(pdf)) as compile_mock:
                response = self.client.post('/api/templates/layout/preview', json={'cv_layout': {'photo': 'none'}, 'focus': focus})
                self.assertEqual(response.status_code, 200)
                response.close()
                analysis = compile_mock.call_args.args[1]
                self.assertEqual(analysis['keywords'], keywords)
                self.assertEqual(analysis['title_suggestion'], title)
                self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.client.post('/api/templates/layout/preview', json={'focus': 'unknown'}).status_code, 400)

    def test_atomic_replace_failure_preserves_valid_original_and_backup(self):
        import os
        replace = os.replace

        def fail_replace(source, destination):
            self.assertEqual(Path(source).parent, self.root)
            self.assertEqual(json.loads(Path(source).read_text())['profile']['phone'], 'Nouveau')
            self.assertEqual(self.path.read_bytes(), self.original)
            raise OSError('simulated disk failure')

        with patch('src.profile_text.os.replace', side_effect=fail_replace):
            with self.assertLogs('mass', level='ERROR'):
                response = self.client.patch('/api/profile/truth/text', json=[operation(['profile', 'phone'], 'Nouveau')])
        self.assertEqual(response.status_code, 500)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(list(self.root.glob('.truth-*')), [])
        with patch('src.profile_text.os.replace', wraps=replace) as atomic:
            updated = save_profile_text(self.root, [operation(['profile', 'phone'], 'Nouveau')])
        atomic.assert_called_once()
        self.assertEqual(json.loads(self.path.read_text()), updated)

    def test_conflict_keeps_newer_facts_untouched(self):
        response = self.client.patch('/api/profile/truth/text', json=[operation(['profile', 'phone'], 'x')], headers={'If-Match': '"stale"'})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertFalse((self.root / 'backups').exists())
        self.assertEqual(self.client.get('/api/profile/truth').headers['ETag'], '"' + truth_revision(fixture()) + '"')


class ProfileTextIsolationTest(AuthFixture, unittest.TestCase):
    def test_authenticated_patch_and_backups_belong_only_to_the_user(self):
        alice, bob = server.app.test_client(), server.app.test_client()
        self.login(alice, email='alice@example.test', sub='alice')
        self.login(bob, email='bob@example.test', sub='bob')
        roots = []
        for client in (alice, bob):
            root = Path(server.app.config['DATA_ROOT']) / 'users' / self.info(client)['user']['id']
            root.mkdir(parents=True, exist_ok=True)
            (root / 'truth.json').write_text(json.dumps(fixture()))
            roots.append(root)
        response = alice.patch('/api/profile/truth/text', json=[operation(['experiences', 'first', 'company'], 'Alice seule')],
                               base_url='https://missora.test', headers={'X-CSRF-Token': self.info(alice)['csrf'], 'X-Workspace': 'f' * 32})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads((roots[0] / 'truth.json').read_text())['experiences'][1]['company'], 'Alice seule')
        self.assertEqual(json.loads((roots[1] / 'truth.json').read_text()), fixture())
        self.assertEqual(len(list((roots[0] / 'backups').glob('truth-*.json'))), 1)
        self.assertFalse((roots[1] / 'backups').exists())
        self.assertEqual(bob.patch('/api/profile/truth/text', json=[operation(['profile', 'phone'], 'No CSRF')], base_url='https://missora.test').status_code, 403)
