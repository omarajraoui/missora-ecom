import unittest

from src.offer_lifecycle import carry_over

NOW = '2026-11-09T22:00:00'


class CarryOverTest(unittest.TestCase):
    def test_offers_of_a_failed_source_stay_for_a_week(self):
        previous = [{'url': 'a', 'source': 'freework', 'last_seen_at': '2026-11-09T14:00:00'},
                    {'url': 'old', 'source': 'freework', 'last_seen_at': '2026-10-20T14:00:00'},
                    {'url': 'b', 'source': 'himalayas', 'last_seen_at': '2026-11-09T14:00:00'}]
        status = {'Free-Work': {'status': 'error'}, 'Himalayas': {'status': 'ok'}}
        result = carry_over(previous, [{'url': 'c', 'source': 'company'}], status, NOW)
        self.assertEqual([offer['url'] for offer in result], ['c', 'a'])
        self.assertTrue(result[1]['carried_over'])

    def test_nothing_is_carried_when_every_source_answered(self):
        previous = [{'url': 'a', 'source': 'freework', 'last_seen_at': NOW}]
        self.assertEqual(carry_over(previous, [], {'Free-Work': {'status': 'ok'}}, NOW), [])


if __name__ == '__main__':
    unittest.main()


class PartialSourceTest(unittest.TestCase):
    def test_only_the_boards_that_failed_keep_their_offers(self):
        previous = [{'url': 'a', 'source': 'company', 'company': 'Theodo', 'last_seen_at': NOW},
                    {'url': 'b', 'source': 'company', 'company': 'Qonto', 'last_seen_at': NOW}]
        status = {'Sites entreprises': {'status': 'partial', 'failed': ['Theodo']}}
        self.assertEqual([offer['url'] for offer in carry_over(previous, [], status, NOW)], ['a'])


class RequalifyTest(unittest.TestCase):
    def test_a_level_read_after_the_scan_changes_the_verdict(self):
        import copy, json, os, shutil, tempfile
        from src.offer_lifecycle import requalify
        from src.opportunity_fit import qualify_offer
        from src.search_profile import load_search_profile
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        for name in ('truth.json', 'search_profile.json'):
            shutil.copy(os.path.join('data', name), folder)
        truth = json.load(open('data/truth.json'))
        offer = {'title': 'Développeur Java React', 'description': 'Java Spring Boot et React, API REST, Docker. ' * 6,
                 'contract': 'Freelance', 'url': 'https://x', 'source': 'freework', 'remote': 'partial', 'days_ago': 1,
                 'location': 'Paris', 'daily_rate_max': 450}
        qualify_offer(offer, truth, load_search_profile(folder))
        self.assertNotEqual(offer['verdict'], 'skip')
        offer['experience_min'] = 5  # the Free-Work page says "senior"
        requalify([offer], folder)
        self.assertEqual(offer['verdict'], 'skip')
