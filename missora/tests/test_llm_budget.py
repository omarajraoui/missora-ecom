import os
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest import mock

from src import llm_budget


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        patcher = mock.patch.dict(os.environ, {"LLM_BUDGET_DIR": self.folder.name, "LLM_MONTHLY_BUDGET_USD": "0.01", "LLM_ENABLED": "1"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.folder.cleanup)

    def test_parallel_calls_cannot_cross_the_budget(self):
        # Each worst case is about 0.0016 $: only six fit in one cent, whatever the timing.
        granted, refused = [], []

        def ask():
            try:
                granted.append(llm_budget.reserve("claude-haiku-5-5", "fast", 10_000, 3000))
            except llm_budget.BudgetExceeded:
                refused.append(1)

        threads = [threading.Thread(target=ask) for _ in range(20)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        worst = llm_budget.worst_case("claude-haiku-5-5", 10_000, 3000)
        self.assertEqual(len(granted), int(0.01 // worst))
        self.assertLessEqual(len(granted) * worst, 0.01)

    def test_real_cost_replaces_the_reservation_and_frees_room(self):
        call = llm_budget.reserve("claude-haiku-5-5", "fast", 10_000, 3000)
        llm_budget.settle(call, "claude-haiku-5-5", 10_000, 2_000)
        self.assertAlmostEqual(llm_budget.summary()["spent_usd"], 0.002, places=4)
        self.assertEqual(llm_budget.summary()["reserved_usd"], 0)

    def test_kill_switch_and_unknown_model(self):
        with mock.patch.dict(os.environ, {"LLM_ENABLED": "0"}):
            with self.assertRaises(llm_budget.ModelDisabled):
                llm_budget.reserve("claude-haiku-5-5", "fast", 100, 100)
        with self.assertRaises(llm_budget.ModelDisabled):
            llm_budget.reserve("unknown-model", "fast", 100, 100)


class AnthropicCallTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        patcher = mock.patch.dict(os.environ, {"LLM_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "sk-test-key",
                                               "LLM_BUDGET_DIR": self.folder.name, "LLM_MONTHLY_BUDGET_USD": "1"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.folder.cleanup)
        from src import local_llm
        self.local_llm = local_llm
        local_llm._anthropic_client = None

    def fake_client(self, text, stop="end_turn"):
        response = SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)],
                                   usage=SimpleNamespace(input_tokens=900, output_tokens=120, cache_creation_input_tokens=0, cache_read_input_tokens=0))
        client = mock.Mock()
        client.messages.create.return_value = response
        return client

    def test_structured_output_haiku_by_default_sonnet_for_edits_and_cost_recorded(self):
        client = self.fake_client('{"title_suggestion": "Développeur React"}')
        with mock.patch("anthropic.Anthropic", return_value=client):
            schema = {"type": "object", "properties": {"title_suggestion": {"type": "string"}}, "required": ["title_suggestion"], "additionalProperties": False}
            self.assertEqual(self.local_llm.call_json("p", schema), {"title_suggestion": "Développeur React"})
            self.local_llm.call_json("p", schema, smart=True)
        first, second = client.messages.create.call_args_list
        self.assertEqual(first.kwargs["model"], "claude-haiku-5-5")
        self.assertEqual(second.kwargs["model"], "claude-sonnet-5-5")
        self.assertEqual(first.kwargs["output_config"]["format"]["type"], "json_schema")
        self.assertNotIn("assistant", [m["role"] for m in first.kwargs["messages"]])
        self.assertEqual(llm_budget.summary()["calls"], 2)

    def test_placeholder_key_and_refused_key_are_clear_errors(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-api03-..."}):
            with self.assertRaisesRegex(RuntimeError, "non configuré"):
                self.local_llm.call_json("p")
        import anthropic
        client = mock.Mock()
        client.messages.create.side_effect = anthropic.PermissionDeniedError("denied", response=mock.Mock(status_code=403, headers={}), body=None)
        with mock.patch("anthropic.Anthropic", return_value=client):
            with self.assertRaisesRegex(RuntimeError, "Clé refusée"):
                self.local_llm.call_json("p")
        self.assertEqual(llm_budget.summary()["reserved_usd"], 0)


if __name__ == "__main__":
    unittest.main()


class UserBudgetTests(BudgetTest):
    def test_each_workspace_has_its_quota_and_global_limit_still_applies(self):
        with mock.patch.dict(os.environ, {'LLM_MONTHLY_BUDGET_USD': '0.006', 'LLM_USER_MONTHLY_BUDGET_USD': '0.003'}):
            llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='a')
            with self.assertRaisesRegex(llm_budget.BudgetExceeded, 'espace'):
                llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='a')
            llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='b')
            with self.assertRaisesRegex(llm_budget.BudgetExceeded, 'Budget mensuel du modèle'):
                llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='c')
            self.assertEqual(llm_budget.summary('a')['calls'], 1)
            self.assertEqual(llm_budget.summary('b')['calls'], 1)

    def test_the_owner_workspace_is_bounded_by_the_global_cap_only(self):
        with mock.patch.dict(os.environ, {'LLM_MONTHLY_BUDGET_USD': '1', 'LLM_USER_MONTHLY_BUDGET_USD': '0.003'}):
            llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='local')
            llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='local')
            self.assertEqual(llm_budget.summary('local')['calls'], 2)

    def test_parallel_user_reservations_are_atomic(self):
        with mock.patch.dict(os.environ, {'LLM_MONTHLY_BUDGET_USD': '1', 'LLM_USER_MONTHLY_BUDGET_USD': '0.01'}):
            accepted = []
            def ask():
                try: accepted.append(llm_budget.reserve('claude-haiku-5-5', 'fast', 10_000, 3000, client_id='a'))
                except llm_budget.BudgetExceeded: pass
            threads = [threading.Thread(target=ask) for _ in range(30)]
            for thread in threads: thread.start()
            for thread in threads: thread.join()
            self.assertEqual(len(accepted), int(0.01 // llm_budget.worst_case('claude-haiku-5-5', 10_000, 3000)))

    def test_original_ledger_migration_preserves_spending(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(llm_budget._db_path())) as db:
            db.execute('CREATE TABLE calls (id TEXT PRIMARY KEY, month TEXT, model TEXT, purpose TEXT, reserved REAL, cost REAL, status TEXT, input_tokens INTEGER, output_tokens INTEGER, created REAL)')
            db.execute('INSERT INTO calls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', ('old', llm_budget.month(), 'claude-haiku-5-5', 'fast', 0.01, 0.001, 'done', 10, 10, 0))
            db.commit()
        self.assertEqual(llm_budget.summary('local')['spent_usd'], 0.001)
        self.assertEqual(llm_budget.summary('other')['spent_usd'], 0)


class OpenAIBudgetTests(BudgetTest):
    def setUp(self):
        super().setUp()
        self.env = mock.patch.dict(os.environ, {'LLM_PROVIDER': 'openai', 'LLM_BASE_URL': 'https://example.test/v1',
            'LLM_API_KEY': 'test-placeholder', 'LLM_MODEL': 'test-model', 'LLM_MODEL_PRICES_JSON': '{"test-model":[0.1,0.5]}'})
        self.env.start(); self.addCleanup(self.env.stop)

    def response(self, content='{}', finish='stop', usage=True):
        response = mock.Mock(status_code=200)
        result = {'choices': [{'finish_reason': finish, 'message': {'content': content}}]}
        if usage: result['usage'] = {'prompt_tokens': 900, 'completion_tokens': 120}
        response.json.return_value = result
        return response

    def test_actual_cost_is_settled_even_when_json_or_completion_is_invalid(self):
        from src.local_llm import call_json
        from src.generation_context import generation_scope
        for content, finish in [('{}', 'stop'), ('bad json', 'stop'), ('{}', 'length')]:
            with generation_scope(client='alice'), mock.patch('src.local_llm.requests.post', return_value=self.response(content, finish)):
                if content == '{}' and finish == 'stop': call_json('prompt')
                else:
                    with self.assertRaises(RuntimeError): call_json('prompt')
        self.assertEqual(llm_budget.summary('alice')['calls'], 3)
        self.assertEqual(llm_budget.summary('alice')['reserved_usd'], 0)
        self.assertGreater(llm_budget.summary('alice')['spent_usd'], 0)
        self.assertEqual(llm_budget.summary('local')['calls'], 0)

    def test_unknown_price_and_disabled_model_prevent_network_calls(self):
        from src.local_llm import call_json
        for env in ({'LLM_MODEL_PRICES_JSON': '{}'}, {'LLM_ENABLED': '0'}, {'LLM_MODEL_PRICES_JSON': '{"test-model":[-1,0]}'}):
            with mock.patch.dict(os.environ, env), mock.patch('src.local_llm.requests.post') as post:
                with self.assertRaises(llm_budget.ModelDisabled): call_json('prompt')
                post.assert_not_called()

    def test_uncertain_billing_keeps_reservation_but_refused_call_releases_it(self):
        from src.local_llm import call_json
        from requests import Timeout
        with mock.patch('src.local_llm.requests.post', side_effect=Timeout):
            with self.assertRaises(RuntimeError): call_json('prompt')
        reserved = llm_budget.summary()['reserved_usd']
        self.assertGreater(reserved, 0)
        with mock.patch('src.local_llm.requests.post', return_value=mock.Mock(status_code=403)):
            with self.assertRaisesRegex(RuntimeError, 'Clé refusée'): call_json('prompt')
        self.assertEqual(llm_budget.summary()['reserved_usd'], reserved)
        with mock.patch('src.local_llm.requests.post', return_value=self.response(usage=False)):
            self.assertEqual(call_json('prompt'), {})
        self.assertGreater(llm_budget.summary()['reserved_usd'], reserved)
