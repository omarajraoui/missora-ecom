import unittest

from src.france_travail_api import NotSubscribed, scrape_france_travail, to_offer

ITEM = {'id': '201ABCD', 'intitule': 'Développeur React (H/F)', 'entreprise': {'nom': 'ACME'},
        'description': 'React, TypeScript, Java Spring Boot.', 'typeContrat': 'CDI', 'lieuTravail': {'libelle': '69 - Lyon 3e'},
        'experienceLibelle': '2 An(s)', 'experienceExige': 'E', 'salaire': {'libelle': 'Annuel de 42000 Euros'},
        'dateCreation': '2026-11-08T10:00:00.000Z'}


class Response:
    def __init__(self, items, status=200):
        self.items, self.status_code = items, status

    def raise_for_status(self):
        pass

    def json(self):
        return {'resultats': self.items}


class FranceTravailApiTest(unittest.TestCase):
    def test_maps_an_api_result_to_an_offer(self):
        offer = to_offer(ITEM)
        self.assertEqual((offer['source'], offer['contract'], offer['location'], offer['experience_min']), ('francetravail', 'CDI', 'Lyon 3e', 2))
        self.assertTrue(offer['url'].endswith('/201ABCD'))
        self.assertEqual(to_offer({**ITEM, 'experienceLibelle': '36 Mois'})['experience_min'], 3)
        self.assertEqual(to_offer({**ITEM, 'experienceExige': 'D'})['experience_min'], 0)

    def test_deduplicates_across_queries_and_stops_on_a_short_page(self):
        calls = []

        def get(url, **kwargs):
            calls.append(kwargs['params'])
            return Response([ITEM])
        offers = scrape_france_travail(keywords=('react', 'java'), contracts=('CDI',), token='t', get=get)
        self.assertEqual(len(offers), 1)
        self.assertEqual(len(calls), 2)

    def test_refused_token_explains_the_subscription(self):
        import src.resolver as resolver
        original = resolver._ft_access_token
        resolver._ft_access_token = lambda: None
        try:
            with self.assertRaises(NotSubscribed):
                scrape_france_travail()
        finally:
            resolver._ft_access_token = original


if __name__ == '__main__':
    unittest.main()
