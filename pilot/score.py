"""Offline scoring. Input rows are replay fixtures, never loaded by the MCP server."""
import json
import sys
from pathlib import Path
from decision import decode, evaluate
from wire import ROOT, cases, TOOLS


def labels():
    return decode((ROOT/'assessment/labels.json').read_text(encoding='utf8'))


def complete(items, expected):
    if not isinstance(items, list) or not all(isinstance(r, dict) and type(r.get('id')) is str for r in items):
        raise ValueError('Invalid record')
    if len(items) != len(expected) or {r['id'] for r in items} != set(expected):
        raise ValueError('Missing, duplicated or unexpected incident')


def check(items):
    expected = labels()
    source = cases()
    complete(items, expected)
    results = {}
    for r in items:
        key = r['id']
        seen = {k: source[key][k] for k in TOOLS.values()}
        proposal = {k: v for k, v in r.items() if k != 'id'}
        results[key] = evaluate(json.dumps(proposal), seen, expected[key])
    return results


if __name__ == '__main__':
    try:
        path = Path(sys.argv[1]) if sys.argv[1:] else ROOT/'assessment/control.json'
        results = check(decode(path.read_text(encoding='utf-8-sig')))
    except (OSError, TypeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
    print(json.dumps(results, indent=2))
    if any(r['invalid'] for r in results.values()):
        sys.exit(2)
    sys.exit(0 if all(r['fully_supported'] for r in results.values()) else 1)
