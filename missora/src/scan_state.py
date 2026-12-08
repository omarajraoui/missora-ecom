"""Durable scan outcomes for the current single-process API deployment.

Workers are not resumed after an API restart: their saved state becomes an
explicit interruption. The last complete offers file remains available.
Multiple API processes require a shared job coordinator before deployment.
"""
import json
import os
from pathlib import Path
import tempfile
import threading
from datetime import datetime, timezone
from uuid import uuid4


class ScanBusy(RuntimeError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


class ScanStateStore:
    def __init__(self):
        self.instance = uuid4().hex
        self.lock = threading.RLock()

    def _write(self, directory, state):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=directory, delete=False) as handle:
                temporary = handle.name
                os.chmod(temporary, 0o600)
                json.dump({**state, '_instance': self.instance}, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, directory / '.scan_state.json')
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)

    def read(self, directory):
        with self.lock:
            empty = {'running': False, 'error': None, 'last_result': None, 'outcome': 'idle'}
            try:
                state = json.loads((Path(directory) / '.scan_state.json').read_text(encoding='utf-8'))
                if not isinstance(state, dict) or not isinstance(state.get('running'), bool):
                    raise ValueError('Invalid scan state')
            except FileNotFoundError:
                return empty
            except (ValueError, UnicodeError):
                return {**empty, 'outcome': 'failed', 'error': 'État du dernier scan illisible. Tu peux relancer un scan.'}
            instance = state.pop('_instance', None)
            if state['running'] and instance != self.instance:
                state.update(running=False, outcome='interrupted', finished_at=_now(),
                             error='Le scan a été interrompu par un redémarrage du serveur. Relance-le ; les derniers résultats restent disponibles.')
                self._write(directory, state)
            return state

    def start(self, directory, kind='offers'):
        with self.lock:
            if self.read(directory)['running']:
                raise ScanBusy('Un scan est déjà en cours.')
            state = {'running': True, 'error': None, 'last_result': None, 'outcome': 'running',
                     'job_id': uuid4().hex, 'kind': kind, 'started_at': _now(), 'finished_at': None}
            self._write(directory, state)
            return state

    def finish(self, directory, job_id, result=None, error=None):
        with self.lock:
            state = self.read(directory)
            # An old worker must never overwrite a newer job's outcome.
            if state.get('job_id') != job_id or not state['running']:
                return False
            state.update(running=False, last_result=result, error=error,
                         outcome='failed' if error else 'succeeded', finished_at=_now())
            self._write(directory, state)
            return True
