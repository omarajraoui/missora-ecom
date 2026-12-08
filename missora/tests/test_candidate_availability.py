import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src.application_message import factual_message, follow_up_message, get_message
from src.compiler import _resolve_location


class CandidateAvailabilityTests(unittest.TestCase):
    truth = {'profile': {'name': 'Alice'}, 'experiences': []}
    offer = {'title': 'Responsable', 'location': 'Lyon', 'remote': 'partial'}

    def test_unknown_facts_never_claim_availability_mobility_or_paris(self):
        for language in ('fr', 'en'):
            text = factual_message(self.offer, self.truth, language)
            for claim in ('immédiatement', 'immediately', 'mobile', 'on site in', 'Paris'):
                self.assertNotIn(claim, text)
        text = follow_up_message({'role': 'Responsable'}, self.truth, self.offer)
        self.assertNotIn('immédiatement', text)
        self.assertNotIn('mobile', text)
        self.assertEqual(_resolve_location(self.truth, {'offer_location': 'Paris'}), ('', ''))

    def test_future_date_and_no_mobility_in_both_languages(self):
        for language, expected in [('fr', '01/01/2099'), ('en', '2099-01-01')]:
            text = factual_message(self.offer, self.truth, language, {'available_from': '2099-01-01', 'mobility': False})
            self.assertIn(expected, text)
            self.assertNotIn('immediately', text)
            self.assertNotIn('immédiatement', text)
            self.assertNotIn('mobile', text)

    def test_omar_keeps_his_approved_facts(self):
        truth = json.loads(Path('data/truth.json').read_text())
        prefs = json.loads(Path('data/search_profile.json').read_text())
        self.assertIn('Disponible immédiatement et mobile à Lyon', factual_message(self.offer, truth, 'fr', prefs))
        self.assertIn('Disponible immédiatement à Paris', factual_message({**self.offer, 'location': 'Paris'}, truth, 'fr', prefs))

    def test_message_cache_refreshes_preferences_but_preserves_edits(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'search_profile.json'
            path.write_text(json.dumps({'available_from': '2020-01-01', 'mobility': True}))
            self.assertIn('mobile à Lyon', get_message(self.offer, self.truth, tmp, use_llm=False)['message'])
            path.write_text('{}')
            self.assertNotIn('mobile', get_message(self.offer, self.truth, tmp, use_llm=False)['message'])
            get_message(self.offer, self.truth, tmp, edited='Texte relu')
            path.write_text(json.dumps({'mobility': True}))
            self.assertEqual(get_message(self.offer, self.truth, tmp, use_llm=False)['message'], 'Texte relu')

    def test_model_cannot_add_unprovided_personal_commitments(self):
        from unittest.mock import patch
        generated = 'Bonjour, votre poste a retenu mon attention. Je suis disponible immédiatement et mobile à Lyon. Je serais ravi d’échanger avec vous. Bien cordialement, Alice'
        with TemporaryDirectory() as tmp, patch.dict('os.environ', {'LLM_PROVIDER': 'ollama'}), \
             patch('src.local_llm.call_json', return_value={'message': generated}):
            result = get_message(self.offer, self.truth, tmp)
            self.assertEqual(result['source'], 'profile')
            self.assertNotIn('immédiatement', result['message'])
            self.assertNotIn('mobile', result['message'])

    def test_full_remote_never_asserts_mobility_even_when_approved(self):
        text = factual_message({**self.offer, 'remote': 'full'}, self.truth, 'fr', {'mobility': True})
        self.assertNotIn('mobile', text)
