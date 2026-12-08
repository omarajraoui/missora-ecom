"""Bridge synchronous work into streamed progress events."""
from contextvars import copy_context
from queue import Queue, Empty
from threading import Thread


def task_events(task):
    events = Queue(maxsize=32)

    def run():
        try:
            result = task(lambda detail: events.put(('progress', detail)))
            events.put(('result', result))
        except Exception as exc:
            events.put(('error', exc))

    context = copy_context()
    worker = Thread(target=lambda: context.run(run), daemon=True)
    worker.start()
    try:
        while True:
            try:
                kind, value = events.get(timeout=10)
            except Empty:
                yield 'progress', 'Génération en cours…'
                continue
            if kind == 'error':
                raise value
            yield kind, value
            if kind == 'result':
                return
    finally:
        # The caller must retain its admission slot until this worker actually stops.
        # Drain progress on disconnect so the bounded queue cannot block the worker.
        while worker.is_alive():
            try:
                events.get(timeout=0.1)
            except Empty:
                pass


def generation_events(offer, truth, user_prompt=None):
    from src.generator import generate_with_claude
    yield from task_events(lambda progress: generate_with_claude(
        offer, truth, user_prompt=user_prompt, progress=progress))
