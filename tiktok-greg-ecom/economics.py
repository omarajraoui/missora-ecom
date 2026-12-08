"""Offline unit economics from an explicitly sourced or hypothetical CSV.

No tax inference, advertising API, ranking score or external side effect.
"""
import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from pathlib import Path

MONEY_FIELDS = (
    'net_revenue_per_order', 'landed_product_cost', 'variable_fees_per_order',
    'returns_allowance_per_order', 'desired_contribution_after_ads',
)


def money(value):
    return format(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP), '.2f')


def evaluate(row):
    result = {key: row.get(key, '') for key in (
        'product_id', 'product_name', 'market', 'currency', 'sources_and_assumptions')}
    missing = [key for key in MONEY_FIELDS if not str(row.get(key) or '').strip()]
    if not row.get('currency', '').strip():
        missing.append('currency')
    if missing:
        return {**result, 'status': 'incomplete', 'missing': missing}
    amounts = {}
    for key in MONEY_FIELDS:
        try:
            value = Decimal(str(row[key]).strip())
        except InvalidOperation:
            return {**result, 'status': 'invalid', 'error': f'{key}: nombre décimal attendu'}
        if not value.is_finite() or value < 0 or value > Decimal('1000000000'):
            return {**result, 'status': 'invalid', 'error': f'{key}: montant positif ou nul et fini attendu, au plus 1 milliard'}
        amounts[key] = value
    contribution = amounts['net_revenue_per_order'] - sum(amounts[key] for key in (
        'landed_product_cost', 'variable_fees_per_order', 'returns_allowance_per_order'))
    target_cpa = contribution - amounts['desired_contribution_after_ads']
    return {
        **result, 'status': 'calculated',
        'contribution_before_ads': money(contribution),
        'break_even_cpa': money(contribution) if contribution > 0 else None,
        'target_max_cpa': money(target_cpa) if target_cpa > 0 else None,
        'target_has_ad_headroom': target_cpa > 0,
        'hypothetical_cpc_scenarios': [
            {'assumed_purchase_conversion_rate': str(rate),
             'max_cpc_for_target': money(target_cpa * rate) if target_cpa > 0 else None}
            for rate in (Decimal('0.005'), Decimal('0.01'), Decimal('0.02'))
        ],
        'interpretation': 'Calcul sous les hypothèses saisies ; demande, fournisseur et rentabilité réelle non validés.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv_file', type=Path)
    args = parser.parse_args()
    try:
        with args.csv_file.open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle)
            required = {'product_id', 'currency', *MONEY_FIELDS}
            if not required.issubset(reader.fieldnames or []):
                parser.error('Colonnes manquantes : utilise le modèle research/products.csv.')
            results = [evaluate(row) for row in reader]
    except (OSError, UnicodeError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return int(any(row['status'] == 'invalid' for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
