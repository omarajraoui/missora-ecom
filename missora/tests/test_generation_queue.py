import threading
import unittest
from unittest.mock import patch
from src.generation_queue import GenerationQueue, QueueFull


class GenerationQueueTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict('os.environ', {'GENERATION_MAX_RUNNING': '2', 'GENERATION_MAX_WAITING': '2',
                             'GENERATION_USER_MAX_RUNNING': '1', 'GENERATION_USER_MAX_WAITING': '1'})
        patcher.start(); self.addCleanup(patcher.stop)
        self.queue = GenerationQueue()

    def test_limits_global_and_per_workspace_then_promotes(self):
        a, b = self.queue.admit('a'), self.queue.admit('b')
        waiting_a, waiting_c = self.queue.admit('a'), self.queue.admit('c')
        for tenant in ('a', 'd'):
            with self.assertRaises(QueueFull): self.queue.admit(tenant)
        a.close()
        self.assertEqual(waiting_a.state, 'running')
        self.assertEqual(waiting_c.state, 'waiting')
        b.close()
        self.assertTrue(waiting_c.wait(0))
        waiting_a.close(); waiting_c.close()
        self.assertFalse(self.queue.busy('a'))
        self.assertEqual(sum(self.queue.running.values()), 0)

    def test_pending_cancel_and_double_close_leave_no_ghost(self):
        running = self.queue.admit('a')
        waiting = self.queue.admit('a')
        waiting.close(); waiting.close(); running.close(); running.close()
        self.assertFalse(self.queue.busy('a'))
        self.assertEqual(self.queue.admit('a').state, 'running')

    def test_concurrent_admission_cannot_exceed_limits(self):
        accepted = []
        def admit():
            try: accepted.append(self.queue.admit('same'))
            except QueueFull: pass
        threads = [threading.Thread(target=admit) for _ in range(30)]
        for thread in threads: thread.start()
        for thread in threads: thread.join()
        self.assertEqual(sorted(t.state for t in accepted), ['running', 'waiting'])
        for ticket in accepted: ticket.close()

    def test_http_429_and_closing_an_unstarted_response_releases_ticket(self):
        import server
        with patch.object(server, 'SUPABASE_URL', ''), patch.object(server, '_generation_queue', self.queue):
            first = self.queue.admit('local')
            second = self.queue.admit('local')
            response = server.app.test_client().post('/api/generate', json={'title': 'Dev'})
            self.assertEqual(response.status_code, 429)
            self.assertIn('file de génération', response.json['error'])
            first.close(); second.close()
            # Waiting response emits progress without starting model work.
            first = self.queue.admit('local')
            response = server.app.test_client().post('/api/generate', json={'title': 'Dev'}, buffered=False)
            self.assertIn(b'waiting', next(iter(response.response)))
            response.close(); first.close()
            self.assertFalse(self.queue.busy('local'))

    def test_disconnect_waits_for_worker_before_releasing_capacity(self):
        from src.generation_progress import task_events
        started, finish, closed = threading.Event(), threading.Event(), threading.Event()
        ticket = self.queue.admit('a')
        def task(progress):
            progress('started'); started.set(); finish.wait(2)
            return 'done'
        stream = task_events(task)
        self.assertEqual(next(stream), ('progress', 'started'))
        def close():
            stream.close(); ticket.close(); closed.set()
        closer = threading.Thread(target=close); closer.start()
        self.assertTrue(started.wait(1)); self.assertTrue(self.queue.busy('a'))
        self.assertFalse(closed.is_set())
        finish.set(); closer.join(2)
        self.assertTrue(closed.is_set()); self.assertFalse(self.queue.busy('a'))
