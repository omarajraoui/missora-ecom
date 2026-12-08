import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from src.document_quality import select_bullets, prose_issues, assess_pdf
from src.profile_language import localize_truth, document_language
from src import local_llm
from src.generation_progress import generation_events


class DocumentQualityTests(unittest.TestCase):
    def setUp(self):
        self.truth = json.loads(Path('data/truth.json').read_text())

    def test_linkedin_dates_and_roles(self):
        exp = {e['id']: e for e in self.truth['experiences']}
        self.assertEqual((exp['freelance']['date_start'], exp['freelance']['date_end']), ('Novembre 2024', 'Juin 2026'))
        self.assertEqual((exp['adria']['date_start'], exp['adria']['date_end']), ('Février 2023', 'Juillet 2023'))
        self.assertEqual((exp['sqli']['date_start'], exp['sqli']['date_end']), ('Mars 2022', 'Août 2022'))
        self.assertEqual(exp['mobiblanc']['date_start'], 'Juillet 2021')

    def test_different_offers_select_relevant_verbatim_facts(self):
        exp = self.truth['experiences'][0]
        java = select_bullets(exp, {'title': 'Java Spring Boot'}, 1)[0]
        automation = select_bullets(exp, {'title': 'n8n agents IA JSON'}, 1)[0]
        self.assertIn('Spring Boot', java)
        self.assertIn('n8n', automation)
        self.assertNotEqual(java, automation)
        self.assertIn(java, exp['bullets_pool']['tech'])

    def test_offer_is_not_proof_of_candidate_skill(self):
        self.assertTrue(prose_issues('Je maîtrise GCP et Kafka.', self.truth))
        self.assertTrue(prose_issues('Je suis spécialiste C / Shell.', self.truth))
        self.assertTrue(prose_issues('Expertise PyTorch et Hugging Face.', self.truth))
        self.assertFalse(prose_issues('Java, Spring Boot, React et Docker.', self.truth))

    def test_no_employee_goal_placeholders_or_departure_story(self):
        for bad in ('Je recherche un CDI.', "Suite au dépôt de bilan d'Atos.", '[Entreprise]', "3 ans d’expérience"):
            self.assertTrue(prose_issues(bad, self.truth), bad)

    def test_reviewed_english_profile_has_same_evidence_count_and_dates(self):
        english = localize_truth(self.truth, 'en')
        self.assertEqual(english['experiences'][0]['date_end'], 'June 2026')
        for fr, en in zip(self.truth['experiences'], english['experiences']):
            self.assertEqual(fr['id'], en['id'])
            self.assertEqual(len(fr['bullets_pool']['tech']), len(en['bullets_pool']['tech']))
        self.assertEqual(self.truth['experiences'][0]['date_end'], 'Juin 2026')
        self.assertEqual(document_language({'description':'We are looking for a developer with Python and React in our team.'}), 'en')
        self.assertEqual(document_language({'title':'Full-Stack Web Developer (Next.js)'}), 'en')
        self.assertEqual(document_language({'title':'Développeur Java Spring Boot freelance'}), 'fr')
        self.assertEqual(document_language({'language':'en'}, 'en français'), 'fr')

    def test_offer_language_uses_description_before_job_title_and_accepts_override(self):
        offer = {'title': 'Software Engineer', 'description': '<p>Nous recherchons un profil pour notre équipe.</p>'}
        self.assertEqual(document_language(offer), 'fr')
        self.assertEqual(document_language({**offer, 'document_language': 'en'}), 'en')
        self.assertEqual(document_language({'title': 'Développeur', 'language': 'en-GB'}), 'en')
        self.assertEqual(document_language({'title': 'Data Engineer', 'description': 'Java / Python / AWS'}), 'en')

    @unittest.skipUnless(shutil.which('pdflatex'), 'TeX Live required')
    def test_cv_photo_depends_on_offer_language(self):
        from src.compiler import compile_cv
        adapted = {'experiences': [
            {'id': exp['id'], 'bullets': exp['bullets_pool']['tech'][:2]}
            for exp in self.truth['experiences']
        ]}
        with tempfile.TemporaryDirectory() as tmp:
            for language in ('fr', 'en'):
                output = Path(tmp) / language
                analysis = {'track': 'tech', 'language': language,
                            'title_suggestion': 'Développeur Java' if language == 'fr' else 'Java Developer',
                            'company_name': 'Client test', 'offer_location': 'Paris'}
                pdf = Path(compile_cv(self.truth, analysis, adapted, str(output)))
                self.assertTrue(pdf.is_file())
                tex = pdf.with_suffix('.tex').read_text()
                log = pdf.with_suffix('.log').read_text()
                self.assertEqual('profile_photo.png' in tex, language == 'fr')
                self.assertEqual('profile_photo.png' in log, language == 'fr')
                self.assertNotIn('yourmail@gmail.com', tex)

    def test_pdf_page_limits_and_overflow_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp)/'letter.pdf'
            pdf.with_suffix('.log').write_text('Output written on letter.pdf (2 pages, 100 bytes).\nOverfull \\hbox (17.0pt too wide)')
            report = assess_pdf(pdf, 'letter')
            self.assertEqual(report['pages'], 2)
            self.assertEqual(len(report['issues']), 2)

    @patch('src.local_llm.call_json')
    def test_english_generation_uses_english_evidence_without_extra_model_calls(self, call):
        call.side_effect = [
            {'title_suggestion':'Software Engineer', 'adapted_summary':'Java, Python and React.', 'keywords':['Java']},
            {'paragraphs':['I would like to discuss your freelance assignment.', 'I developed applications.', 'At Atos, I delivered applications.', 'This assignment fits my background.', 'I would welcome a conversation.']},
        ]
        result = local_llm.generate_local({'title':'Freelance developer','company':'Test client','language':'en'}, self.truth)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(result['analysis']['language'], 'en')
        self.assertIn('Migrated', result['adapted_bullets']['experiences'][0]['bullets'][0])
        self.assertIn('generation_seconds', result['_generation_metrics'])

    @patch('src.generator.generate_with_claude')
    def test_progress_stream_preserves_events_and_result(self, generate):
        def fake(offer, truth, user_prompt=None, progress=None):
            progress('Résumé')
            progress('Lettre')
            return {'analysis': {}}
        generate.side_effect = fake
        self.assertEqual(list(generation_events({}, {})), [('progress','Résumé'),('progress','Lettre'),('result',{'analysis':{}})])

    @patch('src.generator.generate_with_claude', side_effect=RuntimeError('Ollama indisponible'))
    def test_progress_stream_propagates_failures(self, generate):
        with self.assertRaisesRegex(RuntimeError, 'Ollama indisponible'):
            list(generation_events({}, {}))


if __name__ == '__main__':
    unittest.main()
