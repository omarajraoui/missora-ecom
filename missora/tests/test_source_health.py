import unittest
from src.source_health import source_health


class SourceHealthTests(unittest.TestCase):
    def test_success_error_partial_and_legacy_history(self):
        first = source_health({'A': {'status': 'ok', 'fetched': 7}}, {}, '2026-11-01')
        for status in ('error', 'partial'):
            report = source_health({'A': {'status': status, 'fetched': 2}}, first, '2026-11-02')['A']
            self.assertEqual(report['last_success_at'], '2026-11-01')
            self.assertEqual(report['status'], status)
            self.assertEqual(report['fetched'], 2)
        legacy = source_health({'A': {'status': 'error'}}, {'A': {'status': 'ok'}}, 'today', 'yesterday')
        self.assertEqual(legacy['A']['last_success_at'], 'yesterday')
        self.assertIsNone(source_health({'B': {'status': 'error'}}, {}, 'today')['B']['last_success_at'])
        self.assertEqual(source_health({'A': {'status': 'ok'}}, first, 'today')['A']['last_success_at'], 'today')
