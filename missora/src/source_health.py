"""Persist the last complete success without changing collector verdicts."""


def source_health(current, previous, scan_date, previous_scan_date=None):
    result = {}
    for name, report in (current or {}).items():
        prior = (previous or {}).get(name) or {}
        last = prior.get('last_success_at') or (previous_scan_date if prior.get('status') == 'ok' else None)
        result[name] = {**report, 'last_success_at': scan_date if report.get('status') == 'ok' else last}
    return result
