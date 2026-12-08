"""Actual Flask SSE + PDF integration with model responses mocked, no cloud calls."""
import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch


class GenerationApiTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('pdflatex'), 'TeX Live required')
    def test_auto_english_then_manual_french_replaces_documents_in_same_application(self):
        import server
        from src.tracker import get_application, mark_sent

        truth = json.loads(Path('data/truth.json').read_text())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'LLM_PROVIDER': 'anthropic'}):
            old_cwd = Path.cwd()
            try:
                os.chdir(tmp)
                (Path(tmp) / 'data').mkdir()
                db = Path(tmp) / 'applications.db'
                with patch.object(server, 'SUPABASE_URL', ''), patch.object(server, '__file__', str(Path(tmp) / 'server.py')), \
                     patch('src.generator.load_truth', side_effect=lambda *args: copy.deepcopy(truth)), \
                     patch('src.tracker.DB_PATH', str(db)), \
                     patch('src.generator.generate_with_claude', side_effect=RuntimeError('offline')):
                    client = server.app.test_client()
                    offer = {'company': 'Client', 'title': 'Java Developer', 'contract': 'CDI', 'url': 'https://example.test/java',
                             'description': 'We are looking for a developer to work with our Java team.'}

                    def generate(payload):
                        response = client.post('/api/generate', json=payload)
                        events = [json.loads(line[6:]) for line in response.get_data(as_text=True).splitlines() if line.startswith('data: ')]
                        self.assertEqual(events[-1]['status'], 'success', events[-1])
                        return events[-1]['data']

                    english = generate(offer)
                    self.assertEqual(english['analysis']['language'], 'en')
                    self.assertTrue(english['letter_url'].endswith('/Cover_Letter_Omar_Ajraoui.pdf'))
                    self.assertTrue(english['inspo']['letter']['body'].startswith('Your position'))
                    english_letter = Path(english['letter_url'].removeprefix('/api/download/'))
                    self.assertIn('Position:', english_letter.with_suffix('.tex').read_text())
                    self.assertTrue(english['inspo']['application_message'].startswith('Hello,'))
                    app_id = english['application_id']
                    mark_sent(app_id, '2026-11-01')

                    french = generate({**offer, 'document_language': 'fr', '_replace_application_id': app_id})
                    self.assertEqual(french['analysis']['language'], 'fr')
                    self.assertEqual(french['inspo']['offer']['document_language'], 'fr')
                    self.assertTrue(french['letter_url'].endswith('/Lettre_Omar_Ajraoui.pdf'))
                    self.assertTrue(french['inspo']['application_message'].startswith('Bonjour,'))
                    self.assertEqual(french['application_id'], app_id)
                    self.assertEqual(get_application(app_id)['sent_at'], '2026-11-01')
            finally:
                os.chdir(old_cwd)

    def test_batch_pipeline_keeps_verified_paris_location(self):
        from src.generator import generate_for_offer
        truth = json.loads(Path('data/truth.json').read_text())
        from src.fallback_cv import build_inspo
        inspo = build_inspo({'company': 'Client', 'title': 'Java'}, truth)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'LLM_PROVIDER': 'ollama'}):
            old_cwd = Path.cwd()
            try:
                os.chdir(tmp)
                (Path(tmp) / 'data').mkdir()
                with patch('src.generator.DEFAULT_DATA_DIR', 'data'), \
                     patch('src.generator.load_truth', return_value=copy.deepcopy(truth)), \
                     patch('src.generator.generate_with_claude', return_value=copy.deepcopy(inspo)), \
                     patch('src.compiler.compile_cv', side_effect=lambda truth, analysis, adapted, output_dir, **kwargs: (Path(output_dir).mkdir(parents=True, exist_ok=True) or 'cv.pdf')) as compile_cv, \
                     patch('src.compiler.compile_letter', return_value='letter.pdf'), \
                     patch('src.document_quality.assess_pdf', return_value={'issues': [], 'pages': 1}), \
                     patch('src.application_message.get_message', return_value={'message': 'Bonjour, candidature.'}), \
                     patch('src.tracker.add_application'):
                    generate_for_offer({'company': 'Client', 'url': 'https://example.invalid/offer', 'location': 'Lyon'})
                    used_truth = compile_cv.call_args.args[0]
                    self.assertEqual(used_truth['profile']['location'], 'Paris, France')
                    self.assertEqual(used_truth['profile']['addresses'], {})
                    self.assertEqual(used_truth['profile']['locations'], {})
            finally:
                os.chdir(old_cwd)

    @unittest.skipUnless(shutil.which('pdflatex'), 'TeX Live required')
    def test_generate_streams_progress_compiles_and_tracks_without_submitting(self):
        truth = json.loads(Path('data/truth.json').read_text())
        with patch.dict(os.environ, {'SUPABASE_URL':'', 'LLM_PROVIDER':'ollama'}):
            import server
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp)/'data').mkdir()
                old_cwd = Path.cwd()
                try:
                    os.chdir(tmp)
                    with patch.object(server,'SUPABASE_URL',''), patch.object(server,'__file__',str(Path(tmp)/'server.py')), \
                         patch('src.generator.load_truth',return_value=copy.deepcopy(truth)), \
                         patch('src.tracker.add_application', return_value=7) as track, \
                         patch('src.generator._get_client',side_effect=AssertionError('cloud called')), \
                         patch('src.local_llm.call_json',side_effect=[
                             {'title_suggestion':'Ingénieur logiciel Java', 'adapted_summary':'Développement Java, Spring Boot et React.', 'keywords':['Java']},
                             {'paragraphs':['Je vous propose une collaboration freelance.', 'Chez Atos, j’ai développé des applications React.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Je serais ravi de discuter de votre mission.']},
                             {'message': 'Bonjour, je vous propose une collaboration freelance en Java et React. Chez Atos, j’ai développé des applications React. Je serais ravi de discuter de votre mission. Omar Ajraoui'},
                         ]) as model:
                        response = server.app.test_client().post('/api/generate',json={
                            'title':'Mission freelance Java', 'description':'Java Spring Boot React Docker',
                            'company':'Client test', 'location':'Lyon', 'url':'https://example.invalid/fixture',
                        })
                        self.assertEqual(response.status_code,200)
                        events = [json.loads(line[6:]) for line in response.get_data(as_text=True).splitlines() if line.startswith('data: ')]
                        self.assertEqual(events[-1]['status'],'success',events[-1])
                        self.assertTrue(any('1/2' in e['detail'] for e in events))
                        result = events[-1]['data']
                        self.assertEqual(model.call_count,3)
                        self.assertLessEqual(result['pdf_quality']['cv']['pages'],2)
                        self.assertEqual(result['pdf_quality']['letter']['pages'],1)
                        self.assertEqual(result['pdf_quality']['cv']['issues'],[])
                        self.assertIn('total_seconds',result['timings'])
                        self.assertEqual(result['application_id'],7)
                        self.assertTrue(Path(result['cv_url'].removeprefix('/api/download/')).is_file())
                        saved=json.loads((Path(tmp)/'data/latest_inspo.json').read_text())
                        self.assertEqual(saved['analysis']['apply_link'],'https://example.invalid/fixture')
                        self.assertTrue(saved['application_message'].startswith('Bonjour'))
                        self.assertTrue(result['cv_url'].endswith('/CV_Omar_Ajraoui.pdf'))
                        self.assertTrue(result['letter_url'].endswith('/Lettre_Omar_Ajraoui.pdf'))
                        attachment = server.app.test_client().get(result['cv_url'])
                        self.assertIn('CV_Omar_Ajraoui.pdf', attachment.headers['Content-Disposition'])
                        attachment.close()
                        track.assert_called_once()
                finally:
                    os.chdir(old_cwd)

    def test_saved_application_finds_cv_and_letter_after_reload(self):
        with patch.dict(os.environ, {'SUPABASE_URL': ''}):
            import server
            from src.tracker import add_application
            with tempfile.TemporaryDirectory() as tmp:
                old_cwd = Path.cwd()
                try:
                    os.chdir(tmp)
                    out = Path('output/example')
                    out.mkdir(parents=True)
                    cv = out / 'omarajraoui_java_client.pdf'
                    letter = out / 'lettre_omarajraoui_java_client.pdf'
                    cv.write_bytes(b'%PDF-1.4\n')
                    letter.write_bytes(b'%PDF-1.4\n')
                    (out / 'summary.json').write_text(json.dumps({'cv_path': str(cv), 'letter_path': str(letter)}))
                    with patch('src.tracker.DB_PATH', str(Path(tmp) / 'applications.db')), patch.object(server, 'SUPABASE_URL', ''):
                        app_id = add_application('Client', 'Java', 'tech', str(out))
                        response = server.app.test_client().get('/api/applications')
                    self.assertEqual(response.status_code, 200)
                    app = response.json['applications'][0]
                    self.assertEqual(app['id'], app_id)
                    self.assertEqual(app['cv_url'], '/api/download/' + str(cv))
                    self.assertEqual(app['letter_url'], '/api/download/' + str(letter))
                finally:
                    os.chdir(old_cwd)


if __name__ == '__main__':
    unittest.main()
