import json
import tempfile
import unittest
from pathlib import Path

from src.french_jobs import scrape_freework
from src.opportunity_fit import daily_rate, qualify_offer
from src.resolver import annotate_offers
from src.search_profile import load_search_profile

TRUTH = {'experiences': [{'stack': ['Java', 'Spring Boot', 'Docker', 'React']}], 'skills': {}}
SEARCH = {'mastered': ['Azure'], 'notions': ['GCP'], 'title_keywords': ['Java'], 'preferred_cities': ['Paris'], 'experience_years': 3, 'min_daily_rate': 300}
FILLER = "Mission indépendante avec une équipe produit, des tests et un déploiement continu chez le client final, en lien étroit avec les développeurs."


def offer(**fields):
    return {'title': 'Développeur Java', 'description': 'Java Spring Boot Docker. ' + FILLER, 'contract': 'Freelance', 'location': 'Paris',
            'remote': 'partial', 'source': 'freework', 'url': 'https://example.invalid/a', 'days_ago': 2, **fields}


class SearchProfileTests(unittest.TestCase):
    def test_missing_file_gives_an_empty_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(load_search_profile(tmp)['mastered'], [])

    def test_saved_profile_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'search_profile.json').write_text(json.dumps({'mastered': ['Excel'], 'min_daily_rate': 200}))
            profile = load_search_profile(tmp)
            self.assertEqual((profile['mastered'], profile['min_daily_rate'], profile['notions']), (['Excel'], 200, []))

    def test_omar_profile_declares_the_skills_used_for_scoring(self):
        profile = load_search_profile()
        self.assertIn('React', profile['mastered'])
        self.assertNotIn('Azure', profile['mastered'])  # never used on a project
        self.assertIn('GCP', profile['notions'])

    def test_declared_skill_is_no_longer_a_gap(self):
        result = qualify_offer(offer(description='Java Spring Boot. Requirements: Azure et Docker. ' + FILLER), TRUTH, SEARCH)
        self.assertFalse([gap for gap in result['fit_gaps'] if 'non attest' in gap])
        self.assertIn('Azure', result['matched_skills'])

    def test_same_offer_keeps_the_gap_without_a_profile(self):
        result = qualify_offer(offer(description='Java Spring Boot. Requirements: Azure et Docker. ' + FILLER), TRUTH)
        self.assertTrue([gap for gap in result['fit_gaps'] if 'non attest' in gap])

    def test_notion_is_flagged_and_stays_below_a_mastered_skill(self):
        with_notion = qualify_offer(offer(description='Java Spring Boot. Requirements: GCP et Docker. ' + FILLER), TRUTH, SEARCH)
        mastered = qualify_offer(offer(description='Java Spring Boot. Requirements: Azure et Docker. ' + FILLER), TRUTH, SEARCH)
        self.assertIn('Notions seulement : GCP', with_notion['fit_gaps'])
        self.assertLess(with_notion['opportunity_priority'], mastered['opportunity_priority'])


class RateTests(unittest.TestCase):
    def test_reads_a_range_and_a_single_value(self):
        self.assertEqual(daily_rate({'salary': '400-600 €'}), (400, 600))
        self.assertEqual(daily_rate({'salary': '450 €'}), (450, 450))

    def test_reads_the_description(self):
        self.assertEqual(daily_rate({'description': 'TJM : 550 selon profil'}), (550, 550))
        self.assertEqual(daily_rate({'description': 'Budget 500 € par jour'}), (500, 500))

    def test_ignores_other_currencies_and_annual_salaries(self):
        self.assertIsNone(daily_rate({'salary': '£350-550'}))
        self.assertIsNone(daily_rate({'salary': '57000 €'}))
        self.assertIsNone(daily_rate({'description': 'Chiffre d affaires de 500 millions'}))

    def test_low_rate_is_flagged_and_ranked_lower(self):
        low = qualify_offer(offer(salary='250 €'), TRUTH, SEARCH)
        good = qualify_offer(offer(salary='500 €'), TRUTH, SEARCH)
        self.assertTrue(low['rate_low'])
        self.assertFalse(good['rate_low'])
        self.assertLess(low['opportunity_priority'], good['opportunity_priority'])
        self.assertIn('TJM annoncé : 500 € par jour', good['fit_reasons'])


class RankingTests(unittest.TestCase):
    def test_target_title_in_preferred_city_beats_a_vague_remote_title(self):
        target = qualify_offer(offer(), TRUTH, SEARCH)
        vague = qualify_offer(offer(title='Developer', location='Worldwide', remote='full', source='himalayas'), TRUTH, SEARCH)
        self.assertGreater(target['opportunity_priority'], vague['opportunity_priority'])

    def test_verified_offers_stay_first(self):
        result = qualify_offer(offer(salary='900 €'), TRUTH, SEARCH)
        self.assertLess(result['opportunity_priority'], 100)

    def test_ai_trainer_and_game_roles_are_excluded(self):
        for title in ('SWE Infrastructure Specialist (JS/TS/Python) – Freelance AI Trainer Project', 'Python Game Developer (Panda3D)'):
            self.assertEqual(qualify_offer(offer(title=title), TRUTH, SEARCH)['fit_status'], 'exclude')

    def test_technical_trainer_is_still_kept(self):
        self.assertNotEqual(qualify_offer(offer(title='Formateur Java'), TRUTH, SEARCH)['fit_status'], 'exclude')


class ExperienceReadingTests(unittest.TestCase):
    def test_reads_more_french_wordings(self):
        for text, years in (("Minimum de 5 années d'expérience", 5), ("Une expérience de 7 ans en Java", 7), ('Au moins 2 ans sur Java', 2), ("3/5 ans d'expérience", 3)):
            result = qualify_offer(offer(description=f'Java Spring Boot Docker. {text}. {FILLER}'), TRUTH, SEARCH)
            self.assertEqual(result.get('experience_min'), years, text)

    def test_senior_in_the_description_is_not_a_strong_match(self):
        result = qualify_offer(offer(description='Java Spring Boot Docker. Nous recherchons un développeur senior. ' + FILLER), TRUTH, SEARCH)
        self.assertEqual(result['fit_status'], 'review')
        self.assertNotEqual(result['fit_tier'], 'strong')


class LinkKeepingTests(unittest.TestCase):
    def test_past_the_deadline_cached_links_are_kept(self):
        class Fake:
            def resolve(self, url):
                raise AssertionError('no request allowed past the deadline')

            def cached(self, url):
                if url.endswith('known'):
                    return {'apply_url': url, 'chain': [url], 'status': 'resolved', 'reason': '', 'ft_id': None}
                return None
        offers = [{'url': 'https://example.invalid/known'}, {'url': 'https://example.invalid/new'}]
        counts = annotate_offers(offers, 0, resolver=Fake())
        self.assertEqual(counts, {'resolved': 1, 'skipped': 1})
        self.assertEqual(offers[0]['resolution_status'], 'resolved')
        self.assertNotIn('resolution_status', offers[1])


class FreeWorkSourceTests(unittest.TestCase):
    def test_uses_the_requested_skills(self):
        seen = []
        import src.french_jobs as module
        original = module.fetch_public
        module.fetch_public = lambda url: seen.append(url) or '<script id="__NUXT_DATA__">[]</script>'
        try:
            scrape_freework(max_pages=1, skills=['terraform'])
        finally:
            module.fetch_public = original
        self.assertEqual(len(seen), 1)
        self.assertIn('/jobs/terraform?', seen[0])
