import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.search_profile import build_search_profile, load_search_profile, preferences_from_profile
from src.document_quality import select_bullets
from src import local_llm
from src.fallback_cv import build_inspo
from src.application_message import factual_message, get_message
from src.employment import is_salaried, contract_prose_issues


class SignupSourcesTests(unittest.TestCase):
    def test_domain_inferred_from_roles_or_chosen_skills(self):
        for answers in ({'roles': ['Développeuse backend']}, {'roles': ['Ingénieur DevOps']},
                        {'mastered': ['React']}, {'notions': ['Python']}, {'mastered': ['C++']}):
            with self.subTest(answers=answers):
                profile = build_search_profile(answers)
                self.assertEqual(profile['domain'], 'software')
                self.assertIn('freework_skills', profile)
                self.assertIn('blocked_levels', profile)
                preferences_from_profile(profile)
        for roles in ([], ['Comptable'], ['Infirmier'], ['Chef de projet digital']):
            self.assertEqual(build_search_profile({'roles': roles})['domain'], 'general')
        self.assertEqual(build_search_profile({'mastered': ['Java']}, {'domain': 'general'})['domain'], 'software')

    def test_existing_owner_rules_are_unchanged(self):
        profile = load_search_profile()
        edited = build_search_profile({'roles': profile['roles'], 'mastered': profile['mastered']}, profile)
        for key in ('target_titles', 'freework_skills', 'excluded_titles', 'domain'):
            self.assertEqual(edited[key], profile[key])

    def test_every_domain_has_an_authorized_source_without_legacy(self):
        from src.scraper import search_all
        from contextlib import ExitStack
        for answers in ({}, {'roles': ['Comptable']}, {'roles': ['Infirmier']}, {'mastered': ['Python']}):
            with self.subTest(answers=answers), ExitStack() as stack:
                profile = build_search_profile(answers)
                stack.enter_context(patch.dict(os.environ, SCAN_LEGACY_SOURCES='0', USER_PREFS_PATH='/missing/preferences.json'))
                stack.enter_context(patch('src.search_profile.load_search_profile', return_value=profile))
                sources = {}
                for module, name in (('src.remote_jobs', 'scrape_remotive'), ('src.remote_jobs', 'scrape_himalayas'),
                                     ('src.french_jobs', 'scrape_freework'), ('src.french_jobs', 'scrape_freelancerepublik'),
                                     ('src.company_boards', 'scrape_company_boards'), ('src.france_travail_api', 'scrape_france_travail')):
                    sources[name] = stack.enter_context(patch(module + '.' + name, return_value=[]))
                legacy = stack.enter_context(patch('src.scraper.scrape_adzuna', side_effect=AssertionError('legacy')))
                self.assertEqual(search_all(enrich=False, user_prefs={'titles_target': answers.get('roles', [])}), [])
                sources['scrape_remotive'].assert_called_once()
                self.assertIn('Remotive', search_all.source_status)
                legacy.assert_not_called()


class SignupGenerationTests(unittest.TestCase):
    def setUp(self):
        self.truth = json.loads(Path('data/truth.json').read_text())
        self.job = {'title': 'Développeur Java', 'company': 'Example', 'contract': 'CDI', 'language': 'fr'}

    def generate(self, truth, job=None, summary='Java.'):
        with patch('src.local_llm.call_json', side_effect=[
            {'title_suggestion': 'Développeur Java', 'adapted_summary': summary, 'keywords': ['Java']},
            {'paragraphs': ['Ma candidature.', 'Mon parcours.', 'Mes réalisations.', 'Votre équipe.', 'Échangeons.']}]) as call:
            result = local_llm.generate_local(job or self.job, truth)
        return result, call

    def test_generic_counts_do_not_depend_on_experience_ids(self):
        truth = copy.deepcopy(self.truth)
        truth.pop('document_preferences', None)
        for index, exp in enumerate(truth['experiences']):
            exp['id'] = f'new-{index}'
        result, _ = self.generate(truth)
        fallback = build_inspo(self.job, truth)
        expected = [min(n, len(e['bullets_pool']['tech'])) for e, n in zip(truth['experiences'], (4, 4, 3, 2, 2))]
        for draft in (result, fallback):
            self.assertEqual([len(e['bullets']) for e in draft['adapted_bullets']['experiences']], expected)

    def test_owner_selected_bullets_are_exactly_preserved(self):
        result, _ = self.generate(self.truth)
        fallback = build_inspo(self.job, self.truth)
        for draft, old_counts in ((result, {'freelance': 3, 'atos': 4, 'adria': 2, 'sqli': 1}),
                                  (fallback, {'freelance': 4, 'atos': 4, 'adria': 3, 'sqli': 2})):
            for original, selected in zip(self.truth['experiences'], draft['adapted_bullets']['experiences']):
                self.assertEqual(selected['bullets'], select_bullets(original, self.job, old_counts.get(original['id'], 2)))

    def test_all_salaried_contracts_avoid_freelance_and_rates(self):
        for contract in ('CDI', 'CDD', 'Alternance', 'Stage', 'Intérim', 'full-time', 'permanent'):
            job = {**self.job, 'contract': contract}
            with self.subTest(contract=contract):
                self.assertTrue(is_salaried(job))
                message = factual_message(job, self.truth, 'fr')
                self.assertEqual(contract_prose_issues(message, job), [])
                self.assertNotIn('budget journalier', message)
                result, call = self.generate(self.truth, job)
                self.assertIn('poste salarié', call.call_args_list[0].args[0])
                self.assertEqual(contract_prose_issues(json.dumps(result), job), [])
        self.assertTrue(is_salaried({'contract_type': 'CDI'}))
        self.assertTrue(is_salaried({'title': 'Développeur CDI'}))
        self.assertFalse(is_salaried({'contract': 'Freelance'}))
        message = factual_message({**self.job, 'contract': 'Freelance'}, self.truth, 'fr')
        self.assertIn('budget journalier', message)

    def test_bad_model_summary_is_replaced(self):
        result, _ = self.generate(self.truth, summary='Je cherche une mission freelance avec un TJM adapté.')
        self.assertEqual(result['analysis']['adapted_summary'], self.truth['summaries']['tech'])

    def test_valid_salary_wording_is_accepted_by_quality_checks(self):
        result, _ = self.generate(self.truth, summary='Je candidate en CDI pour développer en Java.')
        self.assertEqual(result['analysis']['adapted_summary'], 'Je candidate en CDI pour développer en Java.')
        self.assertFalse(any('salariale' in issue for issue in result['_quality']['issues']))

    def test_bad_letters_retry_then_fall_back_without_freelance_fr_and_en(self):
        experiences = build_inspo(self.job, self.truth)['adapted_bullets']['experiences']
        for language in ('fr', 'en'):
            warnings = []
            with patch('src.local_llm.call_json', return_value={'paragraphs': ['Mission freelance, TJM.', 'Mon parcours.', 'Mes réalisations.', 'Votre équipe.', 'Échangeons.']}) as call:
                body = local_llm.generate_letter({**self.job, 'language': language}, self.truth, experiences, warnings=warnings)
            self.assertEqual(call.call_count, 2)
            self.assertEqual(contract_prose_issues(body, self.job), [])
            self.assertIn('poste salarié', call.call_args.args[0])
            self.assertIn('position' if language == 'en' else 'poste', body)
            self.assertTrue(warnings)

    def test_ollama_message_rejects_freelance_vocabulary_for_salary(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, LLM_PROVIDER='ollama'), \
             patch('src.local_llm.call_json', return_value={'message': 'Bonjour, je vous propose ma candidature pour cette mission freelance. Mon TJM est à discuter avec votre équipe. Cordialement.'}) as call:
            record = get_message(self.job, self.truth, folder)
            self.assertEqual(record['source'], 'profile')
            self.assertEqual(contract_prose_issues(record['message'], self.job), [])
            self.assertIn('poste salarié', call.call_args.args[0])

    def test_old_generated_message_is_refreshed_but_user_edits_are_kept(self):
        from src.application_message import _path, MESSAGE_VERSION
        with tempfile.TemporaryDirectory() as folder:
            path = _path(self.job, self.truth, folder)
            path.parent.mkdir()
            path.write_text(json.dumps({'source': 'ollama', 'version': MESSAGE_VERSION - 1,
                                        'message': 'Ma mission freelance, mon TJM.'}))
            record = get_message(self.job, self.truth, folder, use_llm=False)
            self.assertEqual(record['source'], 'profile')
            self.assertEqual(contract_prose_issues(record['message'], self.job), [])
            edited = get_message(self.job, self.truth, folder, edited='Mon texte personnel.', use_llm=False)
            self.assertEqual(get_message(self.job, self.truth, folder, use_llm=False), edited)
