import unittest
from src.opportunity_fit import qualify_offer
from src.search_profile import build_search_profile, answers_from_profile
from src.search_constraints import preference_gaps


class SearchConstraintsTests(unittest.TestCase):
    def search(self, **kwargs):
        return build_search_profile({'roles': ['Comptable'], 'mastered': ['Paie'], 'contract_types': ['cdi'], 'cities': ['Lyon'], **kwargs})

    def offer(self, **kwargs):
        return {'title': 'Comptable', 'contract': 'CDI', 'url': 'https://example.test/a', 'location': 'Lyon',
                'remote': 'partial', 'description': 'Comptabilité et paie dans le secteur santé. ' * 5, 'source': 'wttj', 'days_ago': 1, **kwargs}

    def test_each_optional_preference_affects_triage(self):
        baseline = qualify_offer(self.offer(), {}, self.search())
        sector = qualify_offer(self.offer(), {}, self.search(preferred_sectors=['santé']))
        self.assertGreater(sector['opportunity_priority'], baseline['opportunity_priority'])
        excluded = qualify_offer(self.offer(), {}, self.search(excluded_keywords=['santé']))
        self.assertEqual(excluded['fit_status'], 'exclude')
        relocated = qualify_offer(self.offer(location='Nantes'), {}, self.search(mobility=True))
        self.assertEqual(relocated['fit_status'], 'review')
        self.assertIn('mobilité', ' '.join(relocated['fit_gaps']))
        preferences = self.search(available_from='2026-12-01', min_annual_salary=45000, working_languages=['Français'])
        result = preference_gaps(self.offer(start_date='2026-11-15', salary='35000-40000 € /an', description='English fluency required.'), preferences)
        self.assertEqual(len(result), 3)

    def test_unknown_or_foreign_salary_is_not_converted(self):
        for salary in ('', '400 € /jour', '50000 USD /an'):
            self.assertEqual(preference_gaps(self.offer(salary=salary), self.search(min_annual_salary=60000)), [])

    def test_settings_roundtrip_and_validation(self):
        search = self.search(available_from='2026-12-01', mobility=True, min_annual_salary=42000,
                             preferred_sectors=['Santé'], excluded_keywords=['Astreinte'], working_languages=['Français'])
        answers = answers_from_profile(search)
        self.assertEqual(answers['preferred_sectors'], ['Santé'])
        self.assertEqual(answers['available_from'], '2026-12-01')
        with self.assertRaises(ValueError):
            self.search(available_from='not-a-date')
        self.assertNotIn('available_from', {'profile': {}}['profile'])
