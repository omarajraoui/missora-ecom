"""Follow an offer link up to the page where Omar can actually apply.

resolve(url) returns {apply_url, chain, status, ft_id, reason}:
- resolved: apply_url is the final application page (or a mailto: link).
- blocked: an anti-bot, a login or robots.txt stopped us; apply_url is the last link reached.
- unresolved: the destination is unknown (dead link, loop, API unavailable...).

Fetched pages are untrusted: only links are read from them, each one is checked again before being
followed (public address, standard port), and anti-bot or login walls are never bypassed.
"""
from dataclasses import dataclass, field
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import threading
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
import requests

MAX_STEPS = 5
USER_AGENT = 'ITKeys/1.0 (personal freelance mission reader)'
HEADERS = {'User-Agent': USER_AGENT, 'Accept-Language': 'fr-FR,fr;q=0.9'}
TIMEOUT = (5, 15)
MAX_BYTES = 2_000_000
DELAY_SECONDS = 1.5
CACHE_PATH = Path(__file__).resolve().parents[1] / 'data/resolver_cache.json'
TTL_RESOLVED = 7 * 86400
TTL_OTHER = 86400

FT_TOKEN_URL = 'https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire'
FT_OFFER_URL = 'https://api.francetravail.io/partenaire/offresdemploi/v2/offres/{}'
FT_SCOPE = 'api_offresdemploiv2 o2dsoffre'

FINAL_HOSTS = (
    'welcomekit.co', 'welcometothejungle.com', 'lever.co', 'greenhouse.io', 'teamtailor.com',
    'myworkdayjobs.com', 'smartrecruiters.com', 'taleo.net', 'spott.io', 'ashbyhq.com',
    'recruitee.com', 'workable.com', 'breezy.hr', 'jobvite.com', 'icims.com',
    'successfactors.com', 'successfactors.eu', 'bamboohr.com', 'personio.de', 'personio.com',
)
LOGIN_WALL_HOSTS = ('linkedin.com', 'indeed.com', 'indeed.fr')
FT_HOSTS = ('francetravail.fr', 'pole-emploi.fr')

BLOCK_STATUSES = {401, 403, 407, 429, 503}
REDIRECT_STATUSES = {301, 302, 303, 307, 308}
LOGIN_PATH = re.compile(r'(?:^|/)(login|log-in|signin|sign-in|sign_in|signup|register|connexion|authentication)(?:/|$)', re.I)
LOGIN_HOST = re.compile(r'^(login|auth|accounts?|sso)\.', re.I)
CHALLENGE_TITLE = re.compile(r'just a moment|attention required|access denied|un instant', re.I)
APPLY_TEXT = re.compile(r"^\s*(je\s+postule|postuler|candidater|apply)\b", re.I)
META_REFRESH_URL = re.compile(r"url\s*=\s*['\"]?([^'\"]+)", re.I)
FT_ID = re.compile(r'/offres/recherche/detail/([0-9A-Za-z]+)')
EMAIL = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')


@dataclass
class Page:
    status: int
    url: str
    headers: dict = field(default_factory=dict)
    text: str = ''


@dataclass
class Step:
    """What a domain handler decided: follow a link, stop here, or give up."""
    action: str  # next | final | unresolved
    url: str = None
    reason: str = ''


def _host(url):
    return (urlsplit(url).hostname or '').lower()


def _on_domain(host, domains):
    return any(host == domain or host.endswith('.' + domain) for domain in domains)


def _normalize(url):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip('/'), parts.query, ''))


def _check_public(url):
    """Raise ValueError unless url targets a public address. Protects the VM metadata server."""
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
        raise ValueError('adresse refusée')
    if parts.port not in (None, 80, 443):
        raise ValueError('port refusé')
    for info in socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(info[4][0].split('%')[0]).is_global:
            raise ValueError('adresse interne refusée')


def http_fetch(url):
    """One GET without following redirects, so that every hop goes through the checks."""
    with requests.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=False, stream=True) as response:
        text = ''
        if 'html' in response.headers.get('Content-Type', 'text/html').lower() or url.endswith('/robots.txt'):
            body = bytearray()
            for chunk in response.iter_content(65536):
                body += chunk
                if len(body) >= MAX_BYTES:
                    break
            text = bytes(body[:MAX_BYTES]).decode(response.encoding or 'utf-8', errors='replace')
        return Page(response.status_code, url, dict(response.headers), text)


def fetch_linkedin_profile(url):
    """Opt-in profile import: exact HTTPS hosts and a public address at every hop."""
    seen = set()
    for _ in range(MAX_STEPS):
        parts = urlsplit(url)
        if (parts.scheme != 'https' or parts.hostname not in ('linkedin.com', 'www.linkedin.com')
                or parts.port not in (None, 443) or not parts.path.startswith('/in/')):
            raise ValueError('URL LinkedIn refusée. Utilise https://www.linkedin.com/in/ton-profil.')
        _check_public(url)
        if url in seen:
            raise ValueError('Boucle de redirections LinkedIn.')
        seen.add(url)
        page = http_fetch(url)
        if page.status not in REDIRECT_STATUSES:
            return page
        location = page.headers.get('Location') or page.headers.get('location')
        if not location:
            raise ValueError('Redirection LinkedIn sans destination.')
        url = urljoin(url, location)
    raise ValueError('Trop de redirections LinkedIn.')


_ft_token = {'value': None, 'expires': 0, 'retry_after': 0}


def _ft_access_token():
    now = time.time()
    if _ft_token['value'] and now < _ft_token['expires']:
        return _ft_token['value']
    client_id, secret = os.environ.get('FT_CLIENT_ID'), os.environ.get('FT_CLIENT_SECRET')
    if not client_id or not secret or now < _ft_token['retry_after']:
        return None
    response = requests.post(FT_TOKEN_URL, timeout=TIMEOUT, data={
        'grant_type': 'client_credentials', 'client_id': client_id,
        'client_secret': secret, 'scope': FT_SCOPE,
    })
    if not response.ok:
        _ft_token['retry_after'] = now + 3600  # Scope not granted yet: do not retry for every offer.
        return None
    payload = response.json()
    _ft_token.update(value=payload['access_token'], expires=now + int(payload.get('expires_in', 600)) - 30)
    return _ft_token['value']


def france_travail_lookup(ft_id):
    """Application link from the Offres d'emploi API, or None while access is not granted."""
    try:
        token = _ft_access_token()
        if not token:
            return None
        response = requests.get(FT_OFFER_URL.format(ft_id), timeout=TIMEOUT,
                                headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
        if not response.ok:
            return None
        offer = response.json()
    except (requests.RequestException, ValueError, KeyError):
        return None
    origin = offer.get('origineOffre') or {}
    partners = origin.get('partenaires') or [{}]
    candidates = ((offer.get('contact') or {}).get('urlPostulation'), partners[0].get('url'), origin.get('urlOrigine'))
    for link in candidates:
        if link and not _on_domain(_host(link), FT_HOSTS):
            return link
    return None


def _apply_link(html, base_url):
    """First link labelled as an application button that leaves the current site."""
    soup = BeautifulSoup(html, 'html.parser')
    for anchor in soup.find_all('a', href=True):
        text = anchor.get_text(' ', strip=True)
        if len(text) > 60 or not APPLY_TEXT.match(text):
            continue
        link = urljoin(base_url, anchor['href'])
        if urlsplit(link).scheme in ('http', 'https') and _host(link) != _host(base_url):
            return link
    return None


def _handle_generic(html, url):
    link = _apply_link(html, url)
    return Step('next', link) if link else Step('final')


def _handle_free_work(html, url):
    script = BeautifulSoup(html, 'html.parser').find('script', id='__NUXT_DATA__')
    if not script:
        return Step('unresolved', reason='Free-Work : données de la page absentes')
    try:
        data = json.loads(script.get_text())
    except ValueError:
        return Step('unresolved', reason='Free-Work : données de la page illisibles')

    def value(index):
        return data[index] if isinstance(index, int) and 0 <= index < len(data) else None

    slug = urlsplit(url).path.rstrip('/').rsplit('/', 1)[-1]
    for item in data:
        if isinstance(item, dict) and 'applicationType' in item and value(item.get('slug')) == slug:
            link, contact = value(item.get('applicationUrl')), value(item.get('applicationContact'))
            for candidate in (link, contact):
                if isinstance(candidate, str) and urlsplit(candidate).scheme in ('http', 'https'):
                    return Step('next', candidate)
            if isinstance(contact, str) and EMAIL.fullmatch(contact.strip()):
                return Step('final', 'mailto:' + contact.strip(), 'Candidature par e-mail')
            return Step('final', reason='Candidature sur Free-Work (compte requis)')
    return Step('unresolved', reason='Free-Work : offre absente de la page')


def _handle_collective(html, url):
    script = BeautifulSoup(html, 'html.parser').find('script', id='__NEXT_DATA__')
    try:
        project = json.loads(script.get_text())['props']['pageProps']['project']
    except (AttributeError, KeyError, TypeError, ValueError):
        return _handle_generic(html, url)
    if not project.get('isExternal'):
        return Step('final', reason='Candidature sur Collective.work (compte requis)')
    link = project.get('scrappedUrl') or _apply_link(html, url)
    return Step('next', link) if link else Step('unresolved', reason='Collective.work : lien externe absent')


HANDLERS = (
    (('free-work.com',), _handle_free_work),
    (('collective.work',), _handle_collective),
)


def _handler_for(host):
    for domains, handler in HANDLERS:
        if _on_domain(host, domains):
            return handler
    return _handle_generic


def _is_challenge(page):
    head = page.text[:20000]
    title = re.search(r'<title[^>]*>(.*?)</title>', head, re.I | re.S)
    if title and CHALLENGE_TITLE.search(title.group(1)):
        return True
    return len(page.text) < 20000 and 'captcha' in head.lower()


def _meta_refresh(html, base_url):
    tag = BeautifulSoup(html[:50000], 'html.parser').find(
        'meta', attrs={'http-equiv': re.compile('^refresh$', re.I)})
    match = META_REFRESH_URL.search(tag.get('content') or '') if tag else None
    return urljoin(base_url, match.group(1).strip()) if match else None


def _is_login(url):
    parts = urlsplit(url)
    return bool(LOGIN_PATH.search(parts.path) or LOGIN_HOST.match(parts.hostname or ''))


class Resolver:
    def __init__(self, fetch=http_fetch, ft_lookup=france_travail_lookup, cache_path=CACHE_PATH,
                 delay=DELAY_SECONDS, sleep=time.sleep, clock=time.time):
        self.fetch, self.ft_lookup = fetch, ft_lookup
        self.cache_path = Path(cache_path) if cache_path else None
        self.delay, self.sleep, self.clock = delay, sleep, clock
        self._last_request = {}
        self._robots = {}
        self._lock = threading.Lock()

    def resolve(self, url, use_cache=True):
        key = _normalize(url)
        if use_cache:
            entry = self._read_cache().get(key)
            if entry and entry.get('expires', 0) > self.clock():
                return entry['result']
        result, cacheable = self._walk(url)
        if cacheable:
            self._write_cache(key, result)
        return result

    def cached(self, url):
        """Returns a still valid result without any network call, or None."""
        entry = self._read_cache().get(_normalize(url))
        return entry['result'] if entry and entry.get('expires', 0) > self.clock() else None

    def _walk(self, start):
        chain, seen = [start], {_normalize(start)}
        ft_id, last_good = None, None

        def done(status, apply_url, reason='', cacheable=True):
            return {'apply_url': apply_url, 'chain': chain, 'status': status,
                    'ft_id': ft_id, 'reason': reason}, cacheable

        current = start
        while True:
            try:
                _check_public(current)
            except ValueError as error:
                return done('unresolved', last_good, f'Lien ignoré : {error}')
            except OSError:
                return done('unresolved', last_good or current, 'Site injoignable', cacheable=False)
            last_good = current
            host = _host(current)

            if _on_domain(host, FT_HOSTS):
                match = FT_ID.search(urlsplit(current).path)
                ft_id = ft_id or (match.group(1) if match else None)
                target = self.ft_lookup(ft_id) if match else None
                if not target:
                    return done('unresolved', current, 'France Travail : lien de candidature non disponible sans accès API')
                step = Step('next', target)
            elif _on_domain(host, LOGIN_WALL_HOSTS):
                return done('blocked', current, 'Site accessible uniquement avec un compte')
            elif _on_domain(host, FINAL_HOSTS):
                return done('resolved', current)
            elif not self._robots_allowed(current):
                return done('blocked', current, 'Page interdite par le robots.txt du site')
            else:
                try:
                    page = self._get(current)
                except requests.RequestException:
                    return done('unresolved', current, 'Site injoignable', cacheable=False)
                step = self._read_page(page, current)
                if isinstance(step, tuple):
                    return done(step[0], current, step[1], cacheable=step[2])

            if step.action == 'final':
                return done('resolved', step.url or current, step.reason)
            if step.action == 'unresolved':
                return done('unresolved', current, step.reason)

            target = step.url
            if _is_login(target):
                return done('blocked', current, 'Connexion requise pour continuer')
            if _normalize(target) in seen:
                chain.append(target)
                return done('unresolved', current, 'Boucle de redirections')
            if len(chain) > MAX_STEPS:
                return done('unresolved', current, f'Plus de {MAX_STEPS} étapes')
            chain.append(target)
            seen.add(_normalize(target))
            current = target

    def _read_page(self, page, url):
        """A Step to carry on with, or a (status, reason, cacheable) tuple to stop."""
        if page.status in REDIRECT_STATUSES:
            location = page.headers.get('Location') or page.headers.get('location')
            if not location:
                return ('unresolved', 'Redirection sans destination', True)
            return Step('next', urljoin(url, location))
        if page.status in BLOCK_STATUSES:
            return ('blocked', f'Accès refusé par le site (HTTP {page.status})', True)
        if page.status >= 500:
            return ('unresolved', f'Erreur du site (HTTP {page.status})', False)
        if page.status != 200:
            return ('unresolved', f'Page indisponible (HTTP {page.status})', True)
        if _is_challenge(page):
            return ('blocked', 'Page de protection anti-robot', True)
        refresh = _meta_refresh(page.text, url)
        if refresh:
            return Step('next', refresh)
        return _handler_for(_host(url))(page.text, url)

    def _get(self, url):
        host = _host(url)
        with self._lock:
            wait = self._last_request.get(host, 0) + self.delay - self.clock()
        if wait > 0:
            self.sleep(wait)
        try:
            return self.fetch(url)
        finally:
            with self._lock:
                self._last_request[host] = self.clock()

    def _robots_allowed(self, url):
        parts = urlsplit(url)
        origin = f'{parts.scheme}://{parts.netloc}'
        if origin not in self._robots:
            rules = None
            try:
                page = self._get(origin + '/robots.txt')
                if page.status == 200:
                    rules = RobotFileParser()
                    rules.parse(page.text.splitlines())
            except requests.RequestException:
                pass
            self._robots[origin] = rules
        rules = self._robots[origin]
        return rules is None or rules.can_fetch('ITKeys', url)

    def _read_cache(self):
        if not self.cache_path:
            return {}
        try:
            return json.loads(self.cache_path.read_text())
        except (OSError, ValueError):
            return {}

    def _write_cache(self, key, result):
        if not self.cache_path:
            return
        ttl = TTL_RESOLVED if result['status'] == 'resolved' else TTL_OTHER
        with self._lock:
            cache = self._read_cache()
            now = self.clock()
            cache = {k: v for k, v in cache.items() if v.get('expires', 0) > now}
            cache[key] = {'expires': now + ttl, 'result': result}
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.cache_path.with_suffix('.tmp')
            temporary.write_text(json.dumps(cache, ensure_ascii=False))
            os.replace(temporary, self.cache_path)


_default = Resolver()


def resolve(url, use_cache=True):
    return _default.resolve(url, use_cache=use_cache)


def annotate_offers(offers, budget_seconds, resolver=None, clock=time.monotonic):
    """Add the resolution fields to offers, best first. Returns the count per status.

    Offers left out when the budget runs out keep their plain url; the cache lets the next scan
    pick up where this one stopped.
    """
    resolver = resolver or _default
    deadline = clock() + budget_seconds
    counts = {}
    for offer in offers:
        status = 'skipped'
        try:
            # Past the deadline, links resolved by an earlier scan stay available without any request.
            result = resolver.resolve(offer.get('url') or '') if clock() < deadline else resolver.cached(offer.get('url') or '')
            if result:
                offer.update(apply_url=result['apply_url'], resolution_chain=result['chain'],
                             resolution_status=result['status'], resolution_reason=result['reason'],
                             ft_id=result['ft_id'])
                status = result['status']
        except Exception as error:  # A broken page must never lose the whole scan.
            print(f"  [liens] {offer.get('url')}: {type(error).__name__}")
            status = 'error'
        counts[status] = counts.get(status, 0) + 1
    return counts


if __name__ == '__main__':
    import sys

    from dotenv import load_dotenv

    load_dotenv()
    for argument in sys.argv[1:]:
        print(json.dumps(resolve(argument, use_cache=False), ensure_ascii=False, indent=2))
