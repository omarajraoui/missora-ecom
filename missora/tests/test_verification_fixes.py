"""The defects found when the audit fixes were checked, kept fixed."""
import json
import unittest
from pathlib import Path

from src.application_message import factual_message
from src.fallback_cv import build_inspo
from src.opportunity_fit import verdict

TRUTH = json.loads(Path('data/truth.json').read_text())
SEARCH = json.loads(Path('data/search_profile.json').read_text())
CANDIDATE = {'available_from': '2026-11-07', 'mobility': True}


class OmarTextsTest(unittest.TestCase):
    def offer(self, location, **extra):
        return {'title': 'Développeur Java React', 'description': 'Java Spring Boot, React. ' * 5, 'company': 'ACME',
                'contract': 'Freelance', 'location': location, 'remote': 'partial', **extra}

    def test_paris_area_and_lyon_keep_their_wording(self):
        self.assertIn('Disponible immédiatement à Paris.', factual_message(self.offer('Île-de-France'), TRUTH, 'fr', CANDIDATE))
        self.assertIn('Disponible immédiatement à Paris.', factual_message(self.offer('92 - Courbevoie'), TRUTH, 'fr', CANDIDATE))
        self.assertIn('Disponible immédiatement et mobile à Lyon', factual_message(self.offer('69002, Lyon'), TRUTH, 'fr', CANDIDATE))

    def test_the_fallback_letter_keeps_availability_and_mobility(self):
        letter = build_inspo(self.offer('Lyon'), TRUTH)['letter']['body']
        self.assertIn('Disponible immédiatement et mobile à Lyon', letter)


class FallbackEnglishTest(unittest.TestCase):
    def test_an_english_fallback_uses_the_translated_achievements(self):
        from src.document_quality import assess_draft
        from src.profile_language import localize_truth
        offer = {'title': 'Fullstack Developer React Java', 'description': 'We build React and Java Spring Boot services. ' * 6,
                 'company': 'ACME', 'contract': 'Freelance', 'location': 'Paris', 'language': 'en'}
        inspo = build_inspo(offer, TRUTH)
        issues = assess_draft({**inspo, 'offer': offer}, localize_truth(TRUTH, 'en'))['issues']
        self.assertFalse([issue for issue in issues if issue.startswith('Réalisation non attestée')], issues)
        self.assertEqual(inspo['analysis']['adapted_summary'], localize_truth(TRUTH, 'en')['summaries']['tech'])


class SalariedCheckTest(unittest.TestCase):
    def test_a_cdi_letter_mentioning_the_cdi_is_not_flagged(self):
        from src.document_quality import assess_draft
        offer = {'title': 'Développeur Java', 'description': 'Java Spring Boot. ' * 5, 'company': 'ACME', 'contract': 'CDI', 'location': 'Paris'}
        inspo = build_inspo(offer, TRUTH)
        inspo['letter']['body'] += '\n\nCe CDI correspond à mon projet.'
        from src.application_message import offer_context
        inspo['offer'] = {**offer_context(offer), 'contract': 'CDI'}
        issues = assess_draft(inspo, TRUTH)['issues']
        self.assertFalse([issue for issue in issues if 'salariale' in issue], issues)


class ExperiencePolicyTest(unittest.TestCase):
    def test_years_only_wished_on_a_covered_stack_are_a_try(self):
        offer = {'fit_gaps': ['5 ans souhaités, stack entièrement couverte : à tenter'], 'focus_rank': 1, 'fit_status': 'review',
                 'fit_tier': 'strong', 'experience_band': 3, 'experience_min': 5, 'daily_rate_max': None}
        self.assertEqual(verdict(offer)[0], 'try')


class RequalifyAfterCacheErrorTest(unittest.TestCase):
    def test_scan_requalifies_even_if_the_level_cache_cannot_be_written(self):
        # The call sits after the try/except, at function level, so an OSError cannot skip it.
        lines = Path('scan_jobs.py').read_text().splitlines()
        call = next(line for line in lines if 'requalify(offers' in line)
        self.assertEqual(len(call) - len(call.lstrip()), 4)

if __name__ == '__main__':
    unittest.main()
