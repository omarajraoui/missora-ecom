import unittest

from src.company_boards import scrape_company_boards


class Response:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


FEEDS = {
    'https://api.lever.co/v0/postings/acme?mode=json': [
        {'text': 'Développeur Java React', 'hostedUrl': 'https://jobs.lever.co/acme/1', 'createdAt': 1793000000000,
         'categories': {'location': 'Paris', 'commitment': 'CDI'}, 'workplaceType': 'hybrid', 'descriptionPlain': 'Java Spring Boot, React.', 'lists': []},
        {'text': 'Account Executive', 'hostedUrl': 'https://jobs.lever.co/acme/2', 'categories': {'location': 'Paris'}},
        {'text': 'Software Engineer', 'hostedUrl': 'https://jobs.lever.co/acme/3', 'categories': {'location': 'New York'}},
    ],
    'https://api.ashbyhq.com/posting-api/job-board/beta': {'jobs': [
        {'title': 'Fullstack Engineer', 'jobUrl': 'https://jobs.ashbyhq.com/beta/1', 'location': 'Lyon, France', 'isRemote': False,
         'workplaceType': 'Hybrid', 'employmentType': 'FullTime', 'descriptionPlain': 'React TypeScript', 'publishedAt': '2026-11-01T00:00:00Z'}]},
}


class CompanyBoardsTest(unittest.TestCase):
    def test_keeps_software_roles_in_france_and_maps_fields(self):
        boards = [{'company': 'Acme', 'ats': 'lever', 'slug': 'acme'}, {'company': 'Beta', 'ats': 'ashby', 'slug': 'beta'}]
        offers = scrape_company_boards(boards, get=lambda url, **_: Response(FEEDS[url]))
        self.assertEqual([offer['title'] for offer in offers], ['Développeur Java React', 'Fullstack Engineer'])
        first, second = offers
        self.assertEqual((first['source'], first['contract'], first['remote'], first['location']), ('company', 'CDI', 'partial', 'Paris'))
        self.assertEqual((second['company'], second['contract'], second['remote']), ('Beta', 'CDI', 'partial'))
        self.assertEqual(first['apply_url'], first['url'])

    def test_a_failing_board_does_not_stop_the_others(self):
        def get(url, **_):
            if 'ashby' in url:
                raise ConnectionError('down')
            return Response(FEEDS[url])
        boards = [{'company': 'Acme', 'ats': 'lever', 'slug': 'acme'}, {'company': 'Beta', 'ats': 'ashby', 'slug': 'beta'}]
        self.assertEqual(len(scrape_company_boards(boards, get=get)), 1)


if __name__ == '__main__':
    unittest.main()


class CompanyBoardsStatusTest(unittest.TestCase):
    def test_failed_boards_are_named_and_unknown_contracts_stay_unknown(self):
        feeds = {'https://api.lever.co/v0/postings/acme?mode=json': [
            {'text': 'Développeur React', 'hostedUrl': 'https://jobs.lever.co/acme/9', 'categories': {'location': 'Paris'}}]}

        def get(url, **_):
            if url not in feeds:
                raise ConnectionError('down')
            return Response(feeds[url])
        boards = [{'company': 'Acme', 'ats': 'lever', 'slug': 'acme'}, {'company': 'Beta', 'ats': 'ashby', 'slug': 'beta'}]
        offers = scrape_company_boards(boards, get=get)
        self.assertEqual(scrape_company_boards.failed, ['Beta'])
        self.assertEqual(offers[0]['contract'], '')

    def test_every_board_down_is_an_error(self):
        def get(url, **_):
            raise ConnectionError('down')
        with self.assertRaises(RuntimeError):
            scrape_company_boards([{'company': 'Beta', 'ats': 'ashby', 'slug': 'beta'}], get=get)
