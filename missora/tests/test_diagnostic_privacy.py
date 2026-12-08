import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from src.generation_context import generation_scope
from src.local_llm import generate_letter
from src.generation_progress import task_events


class DiagnosticPrivacyTests(unittest.TestCase):
    def test_rejected_letter_is_saved_only_in_selected_workspace_including_thread(self):
        truth = json.loads(Path('data/truth.json').read_text())
        experiences = [{'id': exp['id'], 'bullets': exp['bullets_pool']['tech'][:1]} for exp in truth['experiences']]
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'users/a', Path(tmp) / 'users/b'
            b.mkdir(parents=True)
            with generation_scope(a), patch('src.local_llm.call_json', return_value={'paragraphs': ['invalide']}):
                events = list(task_events(lambda progress: generate_letter({}, truth, experiences, warnings=[])))
            self.assertEqual(events[-1][0], 'result')
            self.assertEqual(len(list((a / 'diagnostics').glob('*.json'))), 1)
            self.assertFalse((b / 'diagnostics').exists())
            self.assertEqual((a / 'diagnostics').stat().st_mode & 0o777, 0o700)

    def test_deleting_workspace_removes_diagnostics_and_keeps_other_account(self):
        import server
        with TemporaryDirectory() as tmp, patch.object(server, 'SUPABASE_URL', ''), patch.dict(server.app.config, {'DATA_ROOT': tmp}):
            a, b = (Path(tmp) / 'users' / ('ws-' + character * 32) / 'diagnostics' for character in ('a', 'b'))
            for folder in (a, b):
                folder.mkdir(parents=True); (folder / 'letter.json').write_text('{"response":"private"}')
            response = server.app.test_client().delete('/api/account', json={'confirmation': 'SUPPRIMER'}, headers={'X-Workspace': 'a' * 32})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(a.exists()); self.assertTrue((b / 'letter.json').exists())
