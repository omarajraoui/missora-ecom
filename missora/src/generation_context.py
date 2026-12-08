"""Server-selected workspace identity, propagated to model worker threads."""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import hashlib

_data_dir = ContextVar('generation_data_dir', default=None)
_client_id = ContextVar('generation_client_id', default='local')


def data_dir():
    return Path(_data_dir.get() or Path(__file__).resolve().parents[1] / 'data')


def client_id():
    return _client_id.get()


@contextmanager
def generation_scope(directory=None, client=None):
    root = Path(directory).resolve() if directory else None
    if client is None:
        default = Path(__file__).resolve().parents[1] / 'data'
        client = 'local' if root is None or root == default else (
            root.name if root.parent.name == 'users' else hashlib.sha256(str(root).encode()).hexdigest())
    tokens = _data_dir.set(root), _client_id.set(client)
    try:
        yield
    finally:
        _data_dir.reset(tokens[0])
        _client_id.reset(tokens[1])
