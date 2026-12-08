import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from src.generator import finalize_documents, generate_for_offer
from src.fallback_cv import build_inspo


class FinalizationTests(unittest.TestCase):
    def setUp(self):
        self.truth = json.loads(Path('data/truth.json').read_text())
        self.offer = {'title': 'Java', 'company': 'Client', 'url': 'https://example.test/job'}
        self.inspo = build_inspo(self.offer, self.truth)

    def compiler(self, kind, truth, analysis, adapted, output_dir):
        path = Path(output_dir) / f'{kind}.pdf'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'%PDF')
        path.with_suffix('.log').write_text(f'Output written on {kind}.pdf ({3 if kind == "letter" else 1} pages, 123 bytes).')
        return str(path)

    def test_batch_and_interactive_share_checks_and_saved_warnings(self):
        def cv(truth, analysis, adapted, output_dir, **kw):
            return self.compiler('cv', truth, analysis, adapted, output_dir)
        def letter(letter, truth, output_dir, **kw):
            return self.compiler('letter', truth, {}, {}, output_dir)
        with TemporaryDirectory() as tmp, patch('src.compiler.compile_cv', side_effect=cv), \
             patch('src.compiler.compile_letter', side_effect=letter), \
             patch('src.application_message.get_message', return_value={'message': 'Relu'}), \
             patch('src.tracker.add_application', return_value=42) as track, \
             patch('src.generator.load_truth', return_value=copy.deepcopy(self.truth)), \
             patch('src.generator.generate_with_claude', side_effect=lambda *a, **kw: copy.deepcopy(self.inspo)):
            results = [generate_for_offer(self.offer, tmp),
                       finalize_documents(self.offer, self.truth, copy.deepcopy(self.inspo), data_dir=tmp)]
            for result in results:
                self.assertEqual(result['application_id'], 42)
                saved = json.loads((Path(result['output_dir']) / 'summary.json').read_text())
                self.assertEqual(saved['_pdf_quality']['letter']['pages'], 3)
                self.assertTrue(any('3 pages' in item for item in saved['_validation_warnings']))
                self.assertEqual(saved['_quality']['status'], 'review_required')
            self.assertEqual(track.call_count, 2)
            self.assertIn('_pdf_quality', json.loads((Path(tmp) / 'latest_inspo.json').read_text()))

    def test_failed_validation_never_compiles_or_tracks(self):
        self.inspo['adapted_bullets']['experiences'][0]['bullets'] = ['Fait inventé']
        with TemporaryDirectory() as tmp, patch('src.compiler.compile_cv') as compile_cv, patch('src.tracker.add_application') as track:
            with self.assertRaisesRegex(ValueError, 'profil validé'):
                finalize_documents(self.offer, self.truth, self.inspo, data_dir=tmp)
            compile_cv.assert_not_called(); track.assert_not_called()
            self.assertFalse((Path(tmp) / 'latest_inspo.json').exists())

    def test_pdf_control_failure_does_not_publish_latest_or_tracking(self):
        with TemporaryDirectory() as tmp, patch('src.compiler.compile_cv', return_value='absent.pdf'), \
             patch('src.compiler.compile_letter', return_value='absent.pdf'), \
             patch('src.application_message.get_message', return_value={'message': 'Relu'}), patch('src.tracker.add_application') as track:
            with self.assertRaises(OSError):
                finalize_documents(self.offer, self.truth, self.inspo, data_dir=tmp)
            track.assert_not_called()
            self.assertFalse((Path(tmp) / 'latest_inspo.json').exists())
