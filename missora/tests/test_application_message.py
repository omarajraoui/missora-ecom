import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.application_message import get_message


class MessageTests(unittest.TestCase):
    def setUp(self):
        self.truth = json.loads(Path('data/truth.json').read_text())
        self.offer = {'title': 'Développeur Java Spring Boot', 'description': 'Mission freelance Java avec API REST.', 'company': 'Client', 'url': 'https://example.test/java', 'language': 'fr'}

    def test_draft_survives_reload_and_profile_address_normalization(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = get_message(self.offer, self.truth, tmp, use_llm=False)
            self.assertIn('Java', first['message'])
            get_message(self.offer, self.truth, tmp, edited='Bonjour, voici mon message relu.')
            truth = copy.deepcopy(self.truth)
            truth['profile']['addresses'] = {}
            truth['profile']['locations'] = {}
            saved = get_message(self.offer, truth, tmp)
            self.assertEqual(saved['message'], 'Bonjour, voici mon message relu.')
            other = get_message({**self.offer, 'url': 'https://example.test/other'}, truth, tmp, use_llm=False)
            self.assertNotEqual(saved['message'], other['message'])

    def test_unsupported_claim_uses_factual_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'LLM_PROVIDER': 'ollama'}), patch('src.local_llm.call_json', return_value={'message': 'Bonjour, je suis expert GCP et Kafka et je maîtrise ces outils depuis vingt années pour tous vos projets. Bien cordialement.'}):
            result = get_message(self.offer, self.truth, tmp)
            self.assertEqual(result['source'], 'profile')
            self.assertNotIn('GCP', result['message'])

    def test_english_and_model_outage(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'LLM_PROVIDER': 'ollama'}), patch('src.local_llm.call_json', side_effect=RuntimeError('offline')):
            result = get_message({**self.offer, 'title':'Java Developer', 'language':'en'}, self.truth, tmp)
            self.assertTrue(result['message'].startswith('Hello,'))
            self.assertIn('Your assignment “Java Developer”', result['message'])

    def test_api_persists_edits_and_rejects_empty_message(self):
        import server
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'SUPABASE_URL', ''), patch('src.generator.load_truth', return_value=self.truth), patch('src.application_message._path', return_value=Path(tmp)/'draft.json'), patch.dict(os.environ, {'LLM_PROVIDER':'anthropic'}):
            client=server.app.test_client()
            self.assertEqual(client.post('/api/application-message', json={'offer':self.offer}).status_code,200)
            self.assertEqual(client.put('/api/application-message', json={'offer':self.offer,'message':'Bonjour, message relu.'}).status_code,200)
            self.assertEqual(client.post('/api/application-message', json={'offer':self.offer}).json['message'],'Bonjour, message relu.')
            self.assertEqual(client.put('/api/application-message', json={'offer':self.offer,'message':''}).status_code,400)
