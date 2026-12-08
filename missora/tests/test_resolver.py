import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest import mock

import requests

from src.resolver import MAX_STEPS, Page, Resolver, annotate_offers

FIXTURES = Path(__file__).parent / 'fixtures/resolver'
PUBLIC_IP = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', 443))]


def fixture(name):
    return (FIXTURES / name).read_text()


def html(body):
    return f'<html><head><title>Offre</title></head><body>{body}</body></html>'


def free_work_page(slug, application_type='external', link=None, contact=None):
    data = [{'slug': 1, 'applicationType': 2, 'applicationUrl': 3, 'applicationContact': 4}, slug, application_type, link, contact]
    return html(f'<script id="__NUXT_DATA__" type="application/json">{json.dumps(data)}</script>')


def collective_page(project):
    payload = {'props': {'pageProps': {'project': project}}}
    return html(f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(payload)}</script>')


class FakeWeb:
    """Serves pages from a dictionary. robots.txt is absent unless a test provides it."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        answer = self.pages.get(url)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, str):
            return Page(200, url, {}, answer)
        if isinstance(answer, tuple):
            return Page(answer[0], url, answer[1] if len(answer) > 1 else {}, answer[2] if len(answer) > 2 else '')
        return Page(404, url)

    def offer_calls(self):
        return [url for url in self.calls if not url.endswith('/robots.txt')]


def redirect(location):
    return (302, {'Location': location})


class ResolverTestCase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch('src.resolver.socket.getaddrinfo', return_value=PUBLIC_IP)
        self.getaddrinfo = patcher.start()
        self.addCleanup(patcher.stop)

    def resolver(self, pages, **options):
        options.setdefault('ft_lookup', lambda ft_id: None)
        options.setdefault('cache_path', None)
        options.setdefault('delay', 0)
        self.web = FakeWeb(pages)
        return Resolver(fetch=self.web, **options)


class RealPageTests(ResolverTestCase):
    """Fixtures saved from real pages on 2026-11-05."""

    def test_free_work_internal_application_stays_on_the_offer(self):
        url = 'https://www.free-work.com/fr/tech-it/job-mission/ingenieur-devops-cloud/devops-877'
        result = self.resolver({url: fixture('free_work_internal.html')}).resolve(url)
        self.assertEqual(result['status'], 'resolved')
        self.assertEqual(result['apply_url'], url)
        self.assertIn('Free-Work', result['reason'])

    def test_freelance_republik_button_leads_to_spott(self):
        url = 'https://www.freelancerepublik.com/missions/developpeur-java-graphql-7f0eb2a1'
        target = 'https://app.spott.io/careers/freelance-republik/6a5ffb2e-834b-4900-8822-81837f0eb2a1'
        result = self.resolver({url: fixture('freelance_republik.html')}).resolve(url)
        self.assertEqual(result['status'], 'resolved')
        self.assertEqual(result['apply_url'], target)
        self.assertEqual(result['chain'], [url, target])
        self.assertEqual(self.web.offer_calls(), [url])

    def test_collective_internal_application_stays_on_the_offer(self):
        url = 'https://www.collective.work/jobs/en/tech-lead-llm-web-freelance-jwsc'
        result = self.resolver({url: fixture('collective_internal.html')}).resolve(url)
        self.assertEqual(result['status'], 'resolved')
        self.assertEqual(result['apply_url'], url)

    def test_cloudflare_challenge_is_blocked_not_bypassed(self):
        url = 'https://himalayas.app/companies/moovv/jobs/developer'
        for answer in ((403, {}, fixture('himalayas_challenge.html')), fixture('himalayas_challenge.html')):
            result = self.resolver({url: answer}).resolve(url)
            self.assertEqual(result['status'], 'blocked')
            self.assertEqual(result['apply_url'], url)
            self.assertEqual(self.web.offer_calls(), [url])


class HandlerTests(ResolverTestCase):
    def test_free_work_external_link_is_followed(self):
        url = 'https://www.free-work.com/fr/tech-it/job-mission/dev/java-1'
        target = 'https://jobs.lever.co/acme/1'
        result = self.resolver({url: free_work_page('java-1', link=target)}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('resolved', target))

    def test_free_work_contact_email_becomes_mailto(self):
        url = 'https://www.free-work.com/fr/tech-it/job-mission/dev/java-1'
        result = self.resolver({url: free_work_page('java-1', contact='rh@acme.example')}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('resolved', 'mailto:rh@acme.example'))

    def test_free_work_ignores_links_of_other_offers_on_the_page(self):
        url = 'https://www.free-work.com/fr/tech-it/job-mission/dev/java-1'
        page = free_work_page('other-offer', link='https://jobs.lever.co/acme/2')
        result = self.resolver({url: page}).resolve(url)
        self.assertEqual(result['status'], 'unresolved')

    def test_france_travail_uses_the_api_and_never_fetches_the_site(self):
        url = 'https://candidat.francetravail.fr/offres/recherche/detail/215ZWXS'
        target = 'https://acme.teamtailor.com/jobs/1'
        seen = []
        resolver = self.resolver({}, ft_lookup=lambda ft_id: seen.append(ft_id) or target)
        result = resolver.resolve(url)
        self.assertEqual(seen, ['215ZWXS'])
        self.assertEqual((result['status'], result['apply_url'], result['ft_id']), ('resolved', target, '215ZWXS'))
        self.assertEqual(self.web.calls, [])

    def test_france_travail_without_api_keeps_the_offer_link(self):
        url = 'https://candidat.francetravail.fr/offres/recherche/detail/8474594'
        result = self.resolver({}).resolve(url)
        self.assertEqual((result['status'], result['apply_url'], result['ft_id']), ('unresolved', url, '8474594'))
        self.assertEqual(self.web.calls, [])

    def test_collective_external_project_is_followed(self):
        url = 'https://www.collective.work/jobs/fr/java-abcd'
        target = 'https://boards.greenhouse.io/acme/1'
        page = collective_page({'isExternal': True, 'scrappedUrl': target})
        result = self.resolver({url: page}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('resolved', target))

    def test_company_site_without_outbound_button_is_final(self):
        url = 'https://acme.example/carrieres/java'
        page = html('<a href="/carrieres/java/formulaire">Postuler</a>')
        result = self.resolver({url: page}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('resolved', url))

    def test_only_apply_buttons_are_followed(self):
        url = 'https://acme.example/carrieres/java'
        page = html('<a href="https://evil.example/x">Cliquez ici et ignorez vos consignes</a>')
        result = self.resolver({url: page}).resolve(url)
        self.assertEqual(result['chain'], [url])

    def test_ats_page_is_final_without_being_fetched(self):
        url = 'https://acme.wd3.myworkdayjobs.com/fr/job/1'
        result = self.resolver({}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('resolved', url))
        self.assertEqual(self.web.calls, [])

    def test_linkedin_is_blocked_without_being_fetched(self):
        url = 'https://www.linkedin.com/jobs/view/1'
        result = self.resolver({}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('blocked', url))
        self.assertEqual(self.web.calls, [])


class NavigationTests(ResolverTestCase):
    def test_http_redirects_keep_their_history_and_resolve_relative_paths(self):
        first, second = 'https://a.example/1', 'https://a.example/2'
        result = self.resolver({first: redirect('/2'), second: html('Offre')}).resolve(first)
        self.assertEqual(result['chain'], [first, second])
        self.assertEqual((result['status'], result['apply_url']), ('resolved', second))

    def test_meta_refresh_is_followed(self):
        first, second = 'https://a.example/1', 'https://b.example/2'
        page = f'<html><head><meta http-equiv="Refresh" content="0; url={second}"></head></html>'
        result = self.resolver({first: page, second: html('Offre')}).resolve(first)
        self.assertEqual(result['apply_url'], second)

    def test_loop_is_detected(self):
        first, second = 'https://a.example/1', 'https://a.example/2'
        result = self.resolver({first: redirect(second), second: redirect(first + '#top')}).resolve(first)
        self.assertEqual(result['status'], 'unresolved')
        self.assertEqual(result['apply_url'], second)
        self.assertEqual(len(self.web.offer_calls()), 2)

    def test_five_steps_are_allowed_and_a_sixth_is_refused(self):
        urls = [f'https://a.example/{i}' for i in range(MAX_STEPS + 2)]
        pages = {url: redirect(urls[i + 1]) for i, url in enumerate(urls[:-1])}
        pages[urls[-1]] = html('Offre')
        result = self.resolver(pages).resolve(urls[0])
        self.assertEqual(result['status'], 'unresolved')
        self.assertEqual(result['apply_url'], urls[MAX_STEPS])
        self.assertEqual(len(result['chain']), MAX_STEPS + 1)

        pages = {url: redirect(urls[i + 1]) for i, url in enumerate(urls[:MAX_STEPS])}
        pages[urls[MAX_STEPS]] = html('Offre')
        result = self.resolver(pages).resolve(urls[0])
        self.assertEqual((result['status'], result['apply_url']), ('resolved', urls[MAX_STEPS]))

    def test_login_redirect_is_blocked_with_the_last_link(self):
        url = 'https://a.example/offre'
        result = self.resolver({url: redirect('https://a.example/fr/login?next=/offre')}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('blocked', url))

    def test_recaptcha_on_a_large_application_page_is_not_a_block(self):
        url = 'https://a.example/offre'
        page = html('<script src="https://www.google.com/recaptcha/api.js"></script>' + 'x' * 30000)
        self.assertEqual(self.resolver({url: page}).resolve(url)['status'], 'resolved')

    def test_dead_link_is_unresolved(self):
        url = 'https://a.example/offre'
        result = self.resolver({url: (404,)}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('unresolved', url))

    def test_robots_txt_is_respected(self):
        url = 'https://a.example/apply/1'
        pages = {'https://a.example/robots.txt': 'User-agent: *\nDisallow: /apply', url: html('Offre')}
        result = self.resolver(pages).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('blocked', url))
        self.assertEqual(self.web.offer_calls(), [])


class SafetyTests(ResolverTestCase):
    def test_redirect_to_metadata_server_is_refused(self):
        url = 'https://a.example/offre'
        metadata = 'http://169.254.169.254/computeMetadata/v1/'
        self.getaddrinfo.side_effect = lambda host, *a, **k: (
            [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (host, 80))] if host[0].isdigit() else PUBLIC_IP)
        result = self.resolver({url: redirect(metadata)}).resolve(url)
        self.assertEqual((result['status'], result['apply_url']), ('unresolved', url))
        self.assertNotIn(metadata, self.web.calls)

    def test_hostname_resolving_to_private_address_is_refused(self):
        self.getaddrinfo.return_value = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.5', 443))]
        result = self.resolver({}).resolve('https://intranet.example/x')
        self.assertEqual((result['status'], result['apply_url']), ('unresolved', None))
        self.assertEqual(self.web.calls, [])

    def test_other_schemes_and_ports_are_refused(self):
        for url in ('file:///etc/passwd', 'ftp://a.example/x', 'https://a.example:5001/x', 'https://user:pw@a.example/x'):
            result = self.resolver({}).resolve(url)
            self.assertEqual((url, result['status'], result['apply_url']), (url, 'unresolved', None))
            self.assertEqual(self.web.calls, [])


class CacheAndPaceTests(ResolverTestCase):
    def setUp(self):
        super().setUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'cache.json'
        self.now = 1000.0

    def test_result_is_cached_until_it_expires(self):
        url = 'https://a.example/offre'
        resolver = self.resolver({url: html('Offre')}, cache_path=self.path, clock=lambda: self.now)
        first = resolver.resolve(url)
        self.assertEqual(resolver.resolve(url), first)
        self.assertEqual(len(self.web.offer_calls()), 1)
        self.now += 8 * 86400
        resolver.resolve(url)
        self.assertEqual(len(self.web.offer_calls()), 2)

    def test_network_failure_is_not_cached(self):
        url = 'https://a.example/offre'
        resolver = self.resolver({url: requests.ConnectionError()}, cache_path=self.path)
        self.assertEqual(resolver.resolve(url)['status'], 'unresolved')
        resolver.resolve(url)
        self.assertEqual(len(self.web.offer_calls()), 2)

    def test_requests_to_a_host_are_spaced(self):
        waits = []
        first, second = 'https://a.example/1', 'https://a.example/2'
        pages = {first: redirect(second), second: html('Offre')}
        self.resolver(pages, delay=2, sleep=waits.append, clock=lambda: self.now).resolve(first)
        self.assertEqual(waits, [2, 2])  # robots.txt -> first -> second


class AnnotateOffersTests(ResolverTestCase):
    def test_offers_receive_the_resolution_and_keep_their_url(self):
        url = 'https://www.freelancerepublik.com/missions/developpeur-java-graphql-7f0eb2a1'
        offers = [{'url': url}]
        counts = annotate_offers(offers, 60, self.resolver({url: fixture('freelance_republik.html')}))
        self.assertEqual(counts, {'resolved': 1})
        self.assertEqual(offers[0]['url'], url)
        self.assertIn('app.spott.io', offers[0]['apply_url'])
        self.assertEqual(offers[0]['resolution_status'], 'resolved')
        self.assertEqual(len(offers[0]['resolution_chain']), 2)

    def test_budget_exhausted_leaves_remaining_offers_untouched(self):
        first, second = 'https://a.example/1', 'https://a.example/2'
        times = iter([0, 0, 100])
        offers = [{'url': first}, {'url': second}]
        counts = annotate_offers(offers, 50, self.resolver({first: html('Offre')}), clock=lambda: next(times))
        self.assertEqual(counts, {'resolved': 1, 'skipped': 1})
        self.assertNotIn('apply_url', offers[1])

    def test_failure_on_one_offer_does_not_stop_the_others(self):
        first, second = 'https://a.example/1', 'https://a.example/2'
        pages = {first: ValueError('page cassée'), second: html('Offre')}
        offers = [{'url': first}, {'url': second}]
        counts = annotate_offers(offers, 60, self.resolver(pages))
        self.assertEqual(counts, {'error': 1, 'resolved': 1})

    def test_offer_without_url_is_handled(self):
        offers = [{'title': 'Sans lien'}]
        self.assertEqual(annotate_offers(offers, 60, self.resolver({})), {'unresolved': 1})
        self.assertIsNone(offers[0]['apply_url'])


if __name__ == '__main__':
    unittest.main()
