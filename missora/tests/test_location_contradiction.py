import copy
import unittest
from unittest.mock import patch

from src.opportunity_fit import location_contradiction, qualify_offer


class LocationContradictionTests(unittest.TestCase):
    def offer(self, description):
        return dict(title='Backend Engineer Java', location='France', remote='full',
                    contract='Freelance', source='himalayas', experience_min=3,
                    url='https://example.org/job', score=87,
                    description=description + ' Freelance Java PostgreSQL. ' * 12)

    truth = {'skills': {'backend': ['Java', 'PostgreSQL']}}

    def test_explicit_foreign_job_location_blocks_priority_without_changing_score(self):
        offer = self.offer('Job Location: Vienna, Austria Job Location Type: Remote')
        baseline = copy.deepcopy(offer)
        with patch('src.opportunity_fit.location_contradiction', return_value=None):
            qualify_offer(baseline, self.truth)
        self.assertEqual(baseline['fit_status'], 'priority')
        qualify_offer(offer, self.truth)
        self.assertEqual(offer['fit_status'], 'review')
        self.assertNotEqual(offer['fit_tier'], 'strong')
        self.assertIn('Autriche', offer['location_warning'])
        self.assertEqual(offer['score'], baseline['score'])
        self.assertEqual(offer['matched_skills'], baseline['matched_skills'])
        self.assertEqual(offer['fit_reasons'], baseline['fit_reasons'])

    def test_company_country_is_not_a_job_location(self):
        offer = self.offer('We have customers in Austria and Germany. Our headquarters are in Canada.')
        self.assertIsNone(location_contradiction(offer))
        self.assertIsNone(location_contradiction(self.offer('Entreprise basée en Suisse. Company location: Austria.')))
        qualify_offer(offer, self.truth)
        self.assertEqual(offer['fit_status'], 'priority')

    def test_france_or_explicit_multi_country_location_is_compatible(self):
        for description in ['Job location: Paris, France', 'Location: Austria, Germany or France',
                            'Work location: France. Our clients are in Austria.']:
            with self.subTest(description=description):
                self.assertIsNone(location_contradiction(self.offer(description)))

    def test_explicit_residence_and_french_clause(self):
        for description in ['Must be based in Germany.', 'Lieu du poste : Belgique.',
                            'Work location: Toronto, Canada', 'This role is based in Germany.',
                            'Le poste est basé en Belgique.', 'Job Location: Stockholm, Sweden']:
            with self.subTest(description=description):
                self.assertIsNotNone(location_contradiction(self.offer(description)))

    def test_non_french_feed_unchanged_and_stale_warning_cleared(self):
        offer = self.offer('Job Location: Austria')
        offer['location'] = 'Worldwide'
        self.assertIsNone(location_contradiction(offer))
        offer['location'] = 'France'
        qualify_offer(offer, self.truth)
        self.assertIsNotNone(offer['location_warning'])
        offer['description'] = 'Job Location: France. ' + 'Freelance Java PostgreSQL. ' * 12
        qualify_offer(offer, self.truth)
        self.assertIsNone(offer['location_warning'])
        self.assertEqual(offer['fit_status'], 'priority')

    def test_seniority_exclusion_unchanged(self):
        offer = self.offer('Job Location: Austria')
        offer['experience_min'] = 6
        qualify_offer(offer, self.truth)
        self.assertEqual(offer['fit_status'], 'exclude')
