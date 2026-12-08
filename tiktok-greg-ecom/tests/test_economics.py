import csv
from pathlib import Path
import unittest

from economics import evaluate


class EconomicsTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'examples/hypothetical_product.csv'
        with path.open(encoding='utf-8', newline='') as handle:
            self.row = next(csv.DictReader(handle))

    def test_example_economics_and_conversion_sensitivity(self):
        result = evaluate(self.row)
        self.assertEqual(result['contribution_before_ads'], '100.00')
        self.assertEqual(result['break_even_cpa'], '100.00')
        self.assertEqual(result['target_max_cpa'], '60.00')
        self.assertEqual([item['max_cpc_for_target'] for item in result['hypothetical_cpc_scenarios']], ['0.30', '0.60', '1.20'])

    def test_missing_cost_is_not_assumed_zero(self):
        result = evaluate({**self.row, 'landed_product_cost': ''})
        self.assertEqual(result['status'], 'incomplete')
        self.assertIn('landed_product_cost', result['missing'])
        self.assertNotIn('target_max_cpa', result)

    def test_explicit_zero_is_a_known_value(self):
        result = evaluate({**self.row, 'returns_allowance_per_order': '0'})
        self.assertEqual(result['status'], 'calculated')
        self.assertEqual(result['contribution_before_ads'], '110.00')

    def test_invalid_amounts_are_rejected(self):
        for value in ('NaN', 'Infinity', '-1', 'ten', '1e999999'):
            with self.subTest(value=value):
                self.assertEqual(evaluate({**self.row, 'landed_product_cost': value})['status'], 'invalid')

    def test_no_positive_ad_budget_when_costs_or_target_are_too_high(self):
        for change in ({'landed_product_cost': '260'}, {'desired_contribution_after_ads': '100'}):
            result = evaluate({**self.row, **change})
            self.assertIsNone(result['target_max_cpa'])
            self.assertFalse(result['target_has_ad_headroom'])

    def test_decimal_amounts_are_exact(self):
        result = evaluate({**self.row, 'variable_fees_per_order': '10.10'})
        self.assertEqual(result['contribution_before_ads'], '99.90')
        self.assertEqual(result['target_max_cpa'], '59.90')


if __name__ == '__main__':
    unittest.main()
