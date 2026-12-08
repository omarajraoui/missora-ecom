import json
import unittest
from pathlib import Path

from src.application_message import follow_up_message

TRUTH = json.loads((Path(__file__).resolve().parents[1] / 'data' / 'truth.json').read_text())


class FollowUpMessageTest(unittest.TestCase):
    def message(self, role, **app):
        return follow_up_message({'role': role, 'sent_at': '2026-10-30', 'apply_link': 'https://www.free-work.com/x', **app}, TRUTH, preferences={'available_from': '2026-11-07', 'mobility': True})

    def test_names_the_application_date_and_platform(self):
        text = self.message('Développeur Java React – H/F')
        self.assertIn('« Développeur Java React »', text)
        self.assertIn('envoyée le 30 octobre via Free-Work', text)
        self.assertTrue(text.startswith('Bonjour,'))
        self.assertIn('Bien cordialement,', text)

    def test_quotes_a_profile_achievement_preferring_the_olympics(self):
        text = self.message('Ingénieur DevOps Kubernetes')
        bullets = [b for exp in TRUTH['experiences'] for b in exp['bullets_pool']['tech']]
        self.assertTrue(any(b[1:] in text for b in bullets))
        self.assertIn('Chez Atos', text)

    def test_mobility_outside_paris(self):
        self.assertIn('mobile à Lyon', self.message('Développeur React', location='69002, Lyon'))
        self.assertNotIn('mobile à', self.message('Développeur React', location='75002, Paris, Île-de-France'))

    def test_never_writes_forbidden_phrases(self):
        text = self.message('Développeur Java')
        self.assertNotIn('je me permets', text.lower())
        self.assertNotIn(' ans d', text)


if __name__ == '__main__':
    unittest.main()
