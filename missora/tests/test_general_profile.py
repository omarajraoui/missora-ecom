import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.cv_reader import read_cv, years_of_experience
from src.opportunity_fit import contract_kind, qualify_offer
from src.search_profile import build_search_profile, load_search_profile, preferences_from_profile, suggest_answers

ACCOUNTANT_CV = """MARIE DUPONT
Comptable confirmée
12 rue des Lilas, 69003 Lyon
marie.dupont@example.com | 06 12 34 56 78
linkedin.com/in/marie-dupont

EXPÉRIENCES PROFESSIONNELLES
Comptable - Cabinet Alpha
Janvier 2019 - Présent
• Tenue de la comptabilité de 40 clients
• Établissement des bilans et de la paie

Assistante comptable, Société Beta    03/2015 - 12/2018
• Facturation et recouvrement

FORMATION
DCG Comptabilité 2014
Université Lyon 3

COMPÉTENCES
Comptabilité, Paie, Sage, Excel, Fiscalité

LANGUES
Français : natif
Anglais : courant B2
"""
NURSE_CV = """Karim Benali
Infirmier
Marseille
karim@example.org

Experience
Infirmier en réanimation, CHU de Marseille, 2020 - 2024
Soins infirmiers en service de réanimation

Skills
Soins infirmiers; Urgences
"""


def accountant_search():
    return build_search_profile({'roles': ['Comptable', 'Chef de projet digital'], 'mastered': ['Comptabilité', 'Paie'], 'experience_years': 7,
                                 'contract_types': ['cdi', 'cdd'], 'cities': ['Lyon'], 'accept_remote': False})


def offer(**fields):
    return {'title': 'Comptable H/F', 'description': 'Tenue de la comptabilité et de la paie pour un cabinet de la région. ' * 3, 'contract': 'CDI',
            'location': 'Lyon', 'remote': 'none', 'source': 'wttj', 'url': 'https://example.invalid/a', 'days_ago': 2, **fields}


class CvReaderTests(unittest.TestCase):
    def test_reads_a_french_accounting_cv(self):
        truth = read_cv(ACCOUNTANT_CV)
        profile = truth['profile']
        self.assertEqual(profile['name'], 'Marie Dupont')
        self.assertEqual(profile['current_title'], 'Comptable confirmée')
        self.assertEqual(profile['email'], 'marie.dupont@example.com')
        self.assertEqual(profile['phone'], '06 12 34 56 78')
        self.assertEqual(profile['location'], 'Lyon')
        self.assertIn('linkedin.com/in/marie-dupont', profile['linkedin'])
        self.assertEqual(len(truth['experiences']), 2)
        first, second = truth['experiences']
        self.assertEqual((first['titles']['tech'], first['company']), ('Comptable', 'Cabinet Alpha'))
        self.assertEqual((second['titles']['tech'], second['company']), ('Assistante comptable', 'Société Beta'))
        self.assertIn('Tenue de la comptabilité de 40 clients', first['bullets_pool']['tech'])
        skills = truth['skills']['tech']['Compétences']
        for skill in ('Comptabilité', 'Paie', 'Sage', 'Excel'):
            self.assertIn(skill, skills)
        self.assertEqual([item['lang'] for item in profile['languages']], ['Français', 'Anglais'])
        self.assertEqual(truth['education'][0]['date_end'], '2014')

    def test_reads_another_profession_and_english_headings(self):
        truth = read_cv(NURSE_CV)
        self.assertEqual(truth['profile']['name'], 'Karim Benali')
        self.assertEqual(truth['profile']['location'], 'Marseille')
        self.assertEqual(truth['experiences'][0]['company'], 'CHU de Marseille')
        self.assertIn('Soins infirmiers', truth['skills']['tech']['Compétences'])

    def test_a_section_heading_is_not_a_skill(self):
        self.assertNotIn('Formation', read_cv(ACCOUNTANT_CV)['skills']['tech']['Compétences'])

    def test_unclear_text_stays_empty_and_never_crashes(self):
        for text in ('', 'quelques mots sans structure', '12345\n\n\n'):
            truth = read_cv(text)
            self.assertEqual(truth['experiences'], [])
            self.assertEqual(truth['profile']['email'], '')

    def test_overlapping_periods_count_once(self):
        self.assertEqual(years_of_experience([('2018', '2020'), ('2019', '2020')]), 3)
        self.assertEqual(years_of_experience([('Janvier 2020', 'Décembre 2021')]), 2)
        self.assertIsNone(years_of_experience([]))

    def test_suggestions_come_from_the_cv(self):
        answers = suggest_answers(read_cv(ACCOUNTANT_CV))
        self.assertEqual(answers['roles'][0], 'Comptable confirmée')
        self.assertIn('Paie', answers['mastered'])
        self.assertEqual(answers['cities'], ['Lyon'])
        self.assertGreaterEqual(answers['experience_years'], 7)


class GeneralTriageTests(unittest.TestCase):
    TRUTH = {'experiences': [], 'skills': {}}

    def test_keeps_an_offer_from_another_profession(self):
        result = qualify_offer(offer(), self.TRUTH, accountant_search())
        self.assertNotEqual(result['fit_status'], 'exclude')
        self.assertIn('Paie', result['matched_skills'])

    def test_a_software_job_is_excluded_for_an_accountant(self):
        result = qualify_offer(offer(title='Développeur Java'), self.TRUTH, accountant_search())
        self.assertEqual(result['fit_status'], 'exclude')

    def test_similar_title_of_a_longer_role_is_found(self):
        result = qualify_offer(offer(title='Chef de projet web'), self.TRUTH, accountant_search())
        self.assertNotEqual(result['fit_status'], 'exclude')

    def test_contract_city_and_remote_follow_the_answers(self):
        search = accountant_search()
        self.assertEqual(qualify_offer(offer(contract='Stage'), self.TRUTH, search)['fit_status'], 'exclude')
        self.assertEqual(qualify_offer(offer(location='Lille'), self.TRUTH, search)['fit_status'], 'exclude')
        self.assertEqual(qualify_offer(offer(location='Lille', remote='full'), self.TRUTH, search)['fit_status'], 'exclude')

    def test_remote_is_accepted_when_chosen(self):
        search = build_search_profile({'roles': ['Comptable'], 'contract_types': ['cdi'], 'cities': ['Lyon'], 'accept_remote': True})
        self.assertNotEqual(qualify_offer(offer(location='Lille', remote='full'), self.TRUTH, search)['fit_status'], 'exclude')

    def test_unknown_contract_is_kept_to_confirm_for_salaried_search(self):
        result = qualify_offer(offer(contract=''), self.TRUTH, accountant_search())
        self.assertIn('Type de contrat à confirmer', result['fit_to_confirm'])

    def test_experience_ceiling_follows_the_person(self):
        search = accountant_search()
        kept = qualify_offer(offer(description=offer()['description'] + " 8 ans d'expérience souhaités."), self.TRUTH, search)
        too_much = qualify_offer(offer(description=offer()['description'] + " 15 ans d'expérience exigés."), self.TRUTH, search)
        self.assertEqual(kept['fit_status'], 'review')
        self.assertEqual(too_much['fit_status'], 'exclude')

    def test_senior_title_is_blocked_only_for_junior_profiles(self):
        junior = build_search_profile({'roles': ['Comptable'], 'experience_years': 1, 'contract_types': ['cdi'], 'cities': ['Lyon']})
        self.assertEqual(qualify_offer(offer(title='Comptable senior'), self.TRUTH, junior)['fit_status'], 'exclude')
        self.assertNotEqual(qualify_offer(offer(title='Comptable senior'), self.TRUTH, accountant_search())['fit_status'], 'exclude')

    def test_contract_labels(self):
        for label, kind in (('Freelance', 'freelance'), ('CDI', 'cdi'), ('full-time', 'cdi'), ('CDD 6 mois', 'cdd'), ('Stage', 'stage'), ('Alternance', 'alternance'), ('', '')):
            self.assertEqual(contract_kind(label), kind, label)


class OwnerProfileTests(unittest.TestCase):
    def test_omar_keeps_his_software_rules_and_freelance_search(self):
        profile = load_search_profile()
        self.assertEqual(profile['domain'], 'software')
        self.assertEqual(profile['contract_types'], ['freelance', 'cdi'])  # freelance first, CDI from 40k accepted
        self.assertIn('developpeur', profile['target_titles'])
        self.assertEqual(profile['experience_years'], 3)

    def test_editing_a_software_profile_keeps_its_rules(self):
        edited = build_search_profile({'roles': ['Dev'], 'mastered': ['Java'], 'contract_types': ['freelance'], 'cities': ['Paris'], 'experience_years': 3}, load_search_profile())
        self.assertEqual(edited['domain'], 'software')
        self.assertIn('developpeur', edited['target_titles'])
        self.assertEqual(edited['freework_skills'], load_search_profile()['freework_skills'])

    def test_a_new_profile_never_inherits_software_sources(self):
        self.assertEqual(accountant_search()['freework_skills'], [])
        self.assertEqual(accountant_search()['gap_terms'], [])


class PreferencesTests(unittest.TestCase):
    def test_writes_what_the_search_reads(self):
        prefs = preferences_from_profile(accountant_search(), {'profile': {'current_title': 'Comptable'}})
        self.assertEqual(prefs['titles_target'], ['Comptable', 'Chef de projet digital'])
        self.assertEqual(prefs['contracts'], ['CDI', 'CDD'])
        self.assertEqual(prefs['cities'], ['Lyon'])


class WorkspaceRoutesTests(unittest.TestCase):
    WORKSPACE = 'a' * 32

    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        patches = [patch.object(server, 'SUPABASE_URL', ''), patch.object(server, 'SCAN_PATH', str(self.root / 'none.json'))]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        self.old = Path.cwd()
        import os
        os.chdir(self.root)
        self.addCleanup(os.chdir, self.old)
        (self.root / 'data').mkdir()
        self.client = server.app.test_client()
        self.headers = {'X-Workspace': self.WORKSPACE}

    def test_new_workspace_starts_the_journey_and_owner_data_stays_apart(self):
        before = self.client.get('/api/profile', headers=self.headers).get_json()
        self.assertFalse(before['onboarding_complete'])
        self.assertFalse(before['is_admin'])
        owner = self.client.get('/api/profile').get_json()
        self.assertTrue(owner['is_admin'])

        read = self.client.post('/api/parse-cv', json={'text': ACCOUNTANT_CV}, headers=self.headers).get_json()
        self.assertEqual(read['truth']['profile']['name'], 'Marie Dupont')
        self.assertEqual(self.client.put('/api/profile/truth', json=read['truth'], headers=self.headers).status_code, 200)
        answers = self.client.post('/api/profile/suggest', json=read['truth'], headers=self.headers).get_json()
        self.assertEqual(self.client.put('/api/profile/search', json=answers, headers=self.headers).status_code, 200)

        after = self.client.get('/api/profile', headers=self.headers).get_json()
        self.assertTrue(after['onboarding_complete'])
        folder = self.root / 'data' / 'users' / f'ws-{self.WORKSPACE}'
        self.assertTrue((folder / 'search_profile.json').exists())
        self.assertTrue((folder / 'preferences.json').exists())
        self.assertFalse((self.root / 'data' / 'search_profile.json').exists())
        self.assertFalse((self.root / 'data' / 'truth.json').exists())

    def test_no_scan_before_the_journey_is_finished(self):
        offers = self.client.get('/api/offers', headers=self.headers).get_json()
        self.assertFalse(offers['pending_scan'])
        response = self.client.post('/api/scan', headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()['status'], 'needs_profile')

    def test_applications_are_empty_before_any_cv(self):
        response = self.client.get('/api/applications', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['applications'], [])

    def test_a_bad_workspace_id_falls_back_to_the_owner(self):
        for value in ('../../etc', 'abc', 'A' * 32):
            self.assertEqual(self.client.get('/api/profile', headers={'X-Workspace': value}).get_json()['user_id'], 'local')

    def test_search_needs_a_role(self):
        response = self.client.put('/api/profile/search', json={'roles': []}, headers=self.headers)
        self.assertEqual(response.status_code, 400)

    def test_offers_follow_the_workspace_profile(self):
        folder = self.root / 'data' / 'users' / f'ws-{self.WORKSPACE}'
        folder.mkdir(parents=True)
        (folder / 'truth.json').write_text(json.dumps({'profile': {'name': 'M'}, 'experiences': [], 'skills': {}}))
        (folder / 'search_profile.json').write_text(json.dumps(accountant_search()))
        (folder / 'scan_results.json').write_text(json.dumps({'scan_date': None, 'offers': [offer(), offer(title='Développeur Java', url='https://example.invalid/b')]}))
        offers = self.client.get('/api/offers', headers=self.headers).get_json()['offers']
        self.assertEqual([item['title'] for item in offers], ['Comptable H/F'])
