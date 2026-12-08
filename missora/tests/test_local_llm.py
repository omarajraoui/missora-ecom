import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from src import local_llm
from src.generator import generate_with_claude
from src.compiler import _escape_latex, _run_pdflatex


class LocalGenerationTests(unittest.TestCase):
    def setUp(self):
        # These tests cover Ollama, whatever provider the local .env selects.
        from unittest import mock as _mock
        patcher = _mock.patch.dict('os.environ', {'LLM_PROVIDER': 'ollama'})
        patcher.start()
        self.addCleanup(patcher.stop)
        from src.generation_context import generation_scope
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        scope = generation_scope(folder.name)
        scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)
        self.truth = json.loads(Path('data/truth.json').read_text())
        self.offer = json.loads(Path('examples/offer.json').read_text())

    @patch.dict(os.environ, {'LLM_PROVIDER': 'ollama'})
    @patch('src.generator._get_client', side_effect=AssertionError('Cloud called'))
    @patch('src.local_llm.call_json')
    def test_pipeline_preserves_ids_and_uses_short_calls(self, call, cloud):
        counts = {'freelance': 4, 'atos': 4, 'adria': 3, 'sqli': 2}
        call.side_effect = [
            {'title_suggestion': 'Développeur Java React', 'adapted_summary': 'Java et React.', 'keywords': ['Java']},
            {'paragraphs': ['Je propose mon intervention.', 'Mon expérience.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']},
        ]
        result = generate_with_claude(self.offer, self.truth)
        self.assertEqual(call.call_count, 2)
        self.assertEqual([e['id'] for e in result['adapted_bullets']['experiences']],
                         [e['id'] for e in self.truth['experiences']])
        self.assertEqual(result['analysis']['track'], 'tech')
        self.assertEqual(result['letter']['company_name'], self.offer['company'])
        cloud.assert_not_called()
        for original, selected in zip(self.truth['experiences'], result['adapted_bullets']['experiences']):
            self.assertTrue(all(b in original['bullets_pool']['tech'] for b in selected['bullets']))
        self.assertEqual(result['letter']['body'].count('\n\n'), 4)  # five paragraphs

    def _generation_prefix(self):
        counts = {'freelance': 4, 'atos': 4, 'adria': 3, 'sqli': 2}
        return [
            {'title_suggestion': 'Développeur Java', 'adapted_summary': 'Java.', 'keywords': ['Java']},
        ]

    @patch('src.local_llm.call_json')
    def test_letter_retries_unsupported_numbers(self, call):
        call.side_effect = self._generation_prefix() + [
            {'paragraphs': ['JO Paris 9999.', 'Mon expérience.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']},
            {'paragraphs': ['JO Paris 2024.', 'Mon expérience.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']},
        ]
        result = local_llm.generate_local(self.offer, self.truth)
        self.assertIn('2024', result['letter']['body'])
        self.assertNotIn('9999', result['letter']['body'])
        self.assertEqual(call.call_count, 3)

    @patch('src.local_llm.call_json')
    def test_letter_accepts_education_and_dates_and_passes_them_to_model(self, call):
        experiences = [{'id': e['id'], 'bullets': ['Réalisation attestée.']}
                       for e in self.truth['experiences']]
        call.return_value = {'paragraphs': ['Diplômé d’un Master 2.',
                                            'Mon parcours a débuté en 2020.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']}
        body = local_llm.generate_letter(self.offer, self.truth, experiences)
        self.assertIn('Master 2', body)
        self.assertIn('2020', body)
        self.assertIn('education', call.call_args.args[0])
        self.assertIn('date_start', call.call_args.args[0])
        self.assertEqual(call.call_count, 1)

    @patch('src.local_llm.call_json')
    def test_retry_identifies_number_without_repeating_fabricated_claim(self, call):
        experiences = [{'id': e['id'], 'bullets': ['Réalisation attestée.']}
                       for e in self.truth['experiences']]
        call.side_effect = [
            {'paragraphs': ['Expérience de 9999 ans.', 'Mon parcours.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']},
            {'paragraphs': ['Mon expérience.', 'Mon parcours.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']},
        ]
        local_llm.generate_letter(self.offer, self.truth, experiences, 'Ajoute 9999 ans')
        retry = call.call_args.args[0]
        self.assertNotIn('Expérience de 9999 ans.', retry)
        self.assertIn('Nombres non justifiés : 9999', retry)

    @patch('src.local_llm.call_json')
    def test_overlong_letter_uses_explicit_fallback_after_retry(self, call):
        bad = {'paragraphs': ['mot ' * 340, 'Mon expérience.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']}
        call.side_effect = self._generation_prefix() + [bad, bad]
        result = local_llm.generate_local(self.offer, self.truth)
        self.assertIn('330 mots', result['_validation_warnings'][0])
        self.assertLessEqual(len(result['letter']['body'].split()), 250)

    @patch('src.local_llm.call_json')
    def test_pipeline_falls_back_to_profile_after_two_hallucinations(self, call):
        bad = {'paragraphs': ['500 000 requêtes par jour.',
                              '10 000 utilisateurs simultanés.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']}
        call.side_effect = self._generation_prefix() + [bad, bad]
        result = local_llm.generate_local(self.offer, self.truth)
        self.assertTrue(result['_validation_warnings'])
        self.assertIn('Gabarit factuel utilisé', result['_validation_warnings'][0])
        body = result['letter']['body']
        self.assertNotIn('500 000', body)
        self.assertNotIn('10 000', body)
        self.assertIn(self.truth['experiences'][0]['bullets_pool']['tech'][0], body)
        self.assertLessEqual(len(body.split()), 250)
        self.assertEqual(body.count('\n\n'), 2)

    @patch('src.local_llm.call_json')
    def test_unsupported_summary_uses_profile_without_an_extra_model_call(self, call):
        call.side_effect = [
            {'title_suggestion': 'Expert AWS', 'adapted_summary': 'Expert AWS et Kafka.', 'keywords': ['AWS']},
            {'paragraphs': ['Je propose mon intervention.', 'Mon expérience.', 'Chez Atos, j’ai livré des applications.', 'Cette mission correspond à mon parcours.', 'Échangeons.']},
        ]
        result = local_llm.generate_local(self.offer, self.truth)
        self.assertEqual(result['analysis']['adapted_summary'], self.truth['summaries']['tech'])
        self.assertTrue(result['_validation_warnings'])
        self.assertEqual(call.call_count, 2)

    @patch.dict(os.environ, {'OLLAMA_BASE_URL': 'http://localhost:11434', 'OLLAMA_MODEL': 'qwen3:4B'})
    @patch('src.local_llm.requests.post')
    def test_transport_and_non_thinking_json(self, post):
        post.return_value = Mock(json=lambda: {'message': {'content': '{"body":"OK"}'}, 'done_reason': 'stop'})
        self.assertEqual(local_llm.call_json('test'), {'body': 'OK'})
        payload = post.call_args.kwargs['json']
        self.assertFalse(payload['think'])
        self.assertEqual(payload['model'], 'qwen3:4B')
        self.assertEqual(payload['options']['num_ctx'], 4096)

    @patch('src.local_llm.requests.post')
    def test_truncated_response_fails_explicitly(self, post):
        post.return_value = Mock(json=lambda: {'done_reason': 'length'})
        with self.assertRaisesRegex(RuntimeError, 'tronquée'):
            local_llm.call_json('test')

    @patch('src.local_llm.requests.post', side_effect=local_llm.requests.ConnectionError('refused'))
    def test_connection_error_has_actionable_endpoint(self, post):
        with self.assertRaisesRegex(RuntimeError, 'Ollama indisponible'):
            local_llm.call_json('test')
        self.assertEqual(post.call_count, 1)

    def test_latex_generated_text_is_escaped(self):
        value = _escape_latex(r'\input{secret} 50% & a_b')
        self.assertNotIn(r'\input', value)
        self.assertIn(r'\textbackslash{}input\{secret\}', value)
        self.assertIn(r'50\% \& a\_b', value)

    @patch('src.compiler.subprocess.run')
    def test_compiler_does_not_report_success_on_failure(self, run):
        run.return_value = Mock(returncode=1, stdout=b'missing font')
        with self.assertRaisesRegex(RuntimeError, 'missing font'):
            _run_pdflatex('/tmp/test.tex', '/tmp')
        self.assertIn('-no-shell-escape', run.call_args.args[0])

    @patch('src.compiler.subprocess.run')
    def test_compiler_rejects_missing_pdf(self, run):
        run.return_value = Mock(returncode=0)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, 'PDF absent'):
                _run_pdflatex(str(Path(tmp) / 'test.tex'), tmp)

    @patch.dict(os.environ, {'LLM_PROVIDER': 'wrong'})
    def test_invalid_provider_does_not_call_cloud(self):
        with self.assertRaisesRegex(ValueError, 'Fournisseur'):
            generate_with_claude(self.offer, self.truth)


if __name__ == '__main__':
    unittest.main()


class CandidateCommitmentValidationTests(unittest.TestCase):
    def test_letter_model_cannot_turn_offer_requirements_into_availability(self):
        from src.generation_context import generation_scope
        truth = json.loads(Path('data/truth.json').read_text())
        experiences = [{'id': e['id'], 'bullets': e['bullets_pool']['tech'][:1]} for e in truth['experiences']]
        for claim in ('Je suis disponible immédiatement.', 'I am available immediately.', 'Je suis mobile à Lyon.'):
            bad = {'paragraphs': [claim, 'Mon parcours.', 'Une réalisation.', 'Votre poste.', 'Échangeons.']}
            with tempfile.TemporaryDirectory() as tmp, generation_scope(tmp), patch('src.local_llm.call_json', return_value=bad):
                warnings = []
                body = local_llm.generate_letter({}, truth, experiences, warnings=warnings)
                self.assertNotIn(claim, body)
                self.assertIn('non fournie', warnings[0])
