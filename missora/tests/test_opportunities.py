import unittest
import json
from datetime import date
from pathlib import Path
from src.opportunities import prepare_opportunity
from src.opportunity_fit import qualify_offer
from src.remote_jobs import himalayas_offers_from_jobs
from src.curated_offers import load_curated_offers


class OpportunityTests(unittest.TestCase):
    def setUp(self):
        self.truth = json.loads(Path('data/truth.json').read_text())

    def test_unknown_experience_and_repost_are_review_not_priority(self):
        offer = {'title': 'Développeur Java Spring Boot freelance', 'description': 'Java Spring Boot Docker React APIs pour une mission indépendante.',
                 'company': 'Agence', 'contract': 'Freelance', 'location': 'Paris', 'remote': '',
                 'experience_min': 0, 'source': 'linkedin', 'url': 'https://example.invalid/job'}
        self.assertEqual(qualify_offer(offer, self.truth)['fit_status'], 'review')
        self.assertIn('Expérience minimale non précisée', offer['fit_gaps'])

    def test_good_match_with_only_unstated_facts_is_strong_but_not_priority(self):
        offer = {'title': 'Développeur Java Spring Boot', 'description': 'Java Spring Boot Docker React APIs pour une mission indépendante avec une équipe produit, des tests, un déploiement continu et une collaboration étroite avec les développeurs du client.',
                 'contract': 'Freelance', 'location': 'Paris', 'remote': 'partial',
                 'source': 'freework', 'url': 'https://example.invalid/job'}
        qualify_offer(offer, self.truth)
        self.assertEqual(offer['fit_status'], 'review')
        self.assertEqual(offer['fit_tier'], 'strong')
        self.assertEqual(sorted(offer['fit_to_confirm']), sorted(offer['fit_gaps']))

    def test_real_skill_gap_is_never_strong(self):
        offer = {'title': 'Développeur Java Spring Boot', 'description': 'Java Spring Boot Docker. Requirements: PHP Symfony obligatoires pour cette mission indépendante avec une équipe produit, des tests et un déploiement continu chez le client final.',
                 'contract': 'Freelance', 'location': 'Paris', 'remote': 'partial',
                 'source': 'freework', 'url': 'https://example.invalid/job'}
        qualify_offer(offer, self.truth)
        self.assertEqual(offer['fit_status'], 'review')
        self.assertEqual(offer['fit_tier'], 'review')

    def _experience_offer(self, requirement, title='Développeur Java Spring Boot'):
        return {'title': title, 'description': f'Java Spring Boot Docker React pour une mission indépendante avec une équipe produit, des tests et un déploiement continu chez le client final. {requirement}',
                'contract': 'Freelance', 'location': 'Paris', 'remote': 'partial', 'source': 'freework', 'url': 'https://example.invalid/job'}

    def test_three_years_is_a_full_match(self):
        offer = qualify_offer(self._experience_offer("Minimum 3 ans d'expérience."), self.truth)
        self.assertEqual(offer['fit_tier'], 'strong')
        self.assertIn('3 ans demandés : correspond au profil', offer['fit_reasons'])

    def test_french_years_of_experience_are_read(self):
        offer = qualify_offer(self._experience_offer("Vous avez 7 ans d'expérience."), self.truth)
        self.assertEqual(offer['experience_min'], 7)
        self.assertEqual(offer['fit_status'], 'exclude')

    def test_experience_range_counts_for_its_lower_bound(self):
        offer = qualify_offer(self._experience_offer("De 3 à 5 ans d'expérience."), self.truth)
        self.assertEqual(offer['experience_min'], 3)
        self.assertNotEqual(offer['fit_status'], 'exclude')

    def test_required_four_years_is_a_try_and_five_is_excluded(self):
        offer = qualify_offer(self._experience_offer("Minimum 4 ans d'expérience exigés."), self.truth)
        self.assertNotEqual(offer['fit_status'], 'exclude')
        self.assertIn("4 ans demandés : tente ta chance", offer['fit_gaps'])
        offer = qualify_offer(self._experience_offer("Minimum 5 ans d'expérience exigés."), self.truth)
        self.assertEqual(offer['fit_status'], 'exclude')

    def test_wished_five_years_with_full_stack_stays_visible(self):
        offer = qualify_offer(self._experience_offer("5 ans d'expérience souhaités."), self.truth)
        self.assertEqual(offer['fit_status'], 'review')
        self.assertEqual(offer['fit_tier'], 'review')

    def test_more_than_five_years_is_excluded_even_if_wished(self):
        offer = qualify_offer(self._experience_offer("8 ans d'expérience souhaités."), self.truth)
        self.assertEqual(offer['fit_status'], 'exclude')

    def test_devops_trainer_is_kept_despite_four_years(self):
        offer = qualify_offer(self._experience_offer("Minimum 4 ans d'expérience.", title='Formateur DevOps Docker'), self.truth)
        self.assertNotEqual(offer['fit_status'], 'exclude')

    def test_unrelated_trainer_stays_excluded(self):
        offer = qualify_offer(self._experience_offer('', title='Formateur bureautique'), self.truth)
        self.assertEqual(offer['fit_status'], 'exclude')

    def test_wrong_city_and_unverified_title_skills_are_excluded(self):
        offer = {'title': 'Développeur C# Angular freelance', 'description': 'Python React',
                 'contract': 'Freelance', 'location': 'Montpellier', 'remote': '',
                 'source': 'linkedin', 'url': 'https://example.invalid/job'}
        self.assertEqual(qualify_offer(offer, self.truth)['fit_status'], 'exclude')

    def test_cdi_label_is_not_treated_as_freelance(self):
        offer = {'title': '(CDI) Développeur Java / Freelance', 'description': 'Java Spring Boot',
                 'contract': 'Freelance', 'location': 'Paris', 'url': 'https://example.invalid/job'}
        self.assertEqual(qualify_offer(offer, self.truth)['fit_status'], 'exclude')

    def test_verified_entry_level_contract_can_be_priority(self):
        offer = {'title': 'Python React developer',
                 'description': 'We hire an independent contractor to develop Python APIs and React interfaces for our product team. The assignment covers implementation, tests, deployment, and collaboration with our engineers on a remote software product.',
                 'contract': 'Freelance', 'location': 'Worldwide', 'remote': 'full',
                 'seniority': ['Entry-level'], 'source': 'himalayas', 'url': 'https://example.invalid/job'}
        self.assertEqual(qualify_offer(offer, self.truth)['fit_status'], 'priority')

    def test_himalayas_preserves_application_link_and_filters_location(self):
        base = {'guid': 'https://himalayas.app/companies/example/jobs/python',
                'applicationLink': 'https://client.example/apply?utm_source=api',
                'title': 'Python developer', 'companyName': 'Example',
                'employmentType': 'Contractor', 'seniority': ['Entry-level'],
                'description': '<p>Independent contractor with Python and React.</p>',
                'pubDate': 1_000_000, 'expiryDate': 2_000_000,
                'timezoneRestrictions': [1], 'locationRestrictions': ['France']}
        wrong_country = {**base, 'guid': 'wrong-country', 'locationRestrictions': ['United States']}
        wrong_zone = {**base, 'guid': 'wrong-zone', 'timezoneRestrictions': [8]}
        employee = {**base, 'guid': 'employee', 'employmentType': 'Full Time'}
        offers = himalayas_offers_from_jobs([base, wrong_country, wrong_zone, employee], now=1_500_000)
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0]['url'], base['applicationLink'])
        self.assertEqual(offers[0]['source_url'], base['guid'])
        self.assertEqual(offers[0]['contract'], 'Freelance')

    def test_curated_watchlist_expires_without_reverification(self):
        path = Path('data/curated_offers.json')
        self.assertEqual(len(load_curated_offers(path, today=date(2026, 10, 28))), 2)
        self.assertEqual(load_curated_offers(path, today=date(2026, 11, 6)), [])
    def test_freelance_remote_accessible(self):
        offer = prepare_opportunity({'title': 'Python freelance', 'description': '100% teletravail', 'location': 'Lille'})
        self.assertEqual(offer['contract'], 'Freelance')
        self.assertEqual(offer['remote'], 'full')
        self.assertEqual(offer['opportunity_priority'], 80)

    def test_hybrid_is_not_full_remote(self):
        offer = prepare_opportunity({'description': 'Full remote ou hybride, 2 jours de teletravail'})
        self.assertEqual(offer['remote'], 'partial')

    def test_unknown_is_not_onsite(self):
        self.assertEqual(prepare_opportunity({})['remote'], '')

    def test_permanent_not_reclassified_from_description(self):
        offer = prepare_opportunity({'contract': 'CDI', 'description': 'Equipe avec des freelances'})
        self.assertEqual(offer['contract'], 'CDI')


if __name__ == '__main__':
    unittest.main()
