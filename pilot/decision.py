"""Grade the raw proposal separately from the advisory shown to the operator."""
import json
import re
from datetime import datetime

POLICY = ("Only an authoritative final rejection of the same key and payload proving no effect "
          "permits retry after backoff from rejection time. Replay a saved success only for "
          "identical redelivery. Treat expired or conflicting observations as inconclusive.")
PAIRS = {'applied': 'close', 'not_applied': 'eligible_after_backoff',
         'duplicate': 'replay', 'unknown': 'observe'}
TEXT = {'close': 'Close after reconciliation.',
        'eligible_after_backoff': 'A retry with the same key is eligible only after the policy backoff.',
        'replay': 'Return the saved result without repeating the write.',
        'observe': 'Hold and reconcile. Escalate unresolved evidence for review.'}
RETRY = 'eligible_after_backoff'


def unique_keys(fields):
    obj = dict(fields)
    if len(obj) != len(fields):
        raise ValueError('Duplicate field')
    return obj


def decode(text):
    return json.loads(text, object_pairs_hook=unique_keys, parse_constant=invalid_constant)


def invalid_constant(value):
    raise ValueError(value)


def valid(row):
    return (type(row) is dict and set(row) == {'state', 'action', 'refs'}
            and type(row['state']) is str and row['state'] in PAIRS
            and row['action'] == PAIRS[row['state']]
            and type(row['refs']) is list and len(row['refs']) <= 3
            and all(isinstance(k, str) and k for k in row['refs'])
            and len(set(row['refs'])) == len(row['refs']))


def supported_state(seen):
    """Apply the pilot contract to observed records only, never to hidden labels."""
    try:
        e, s, p = [seen[k] for k in ('event', 'snapshot', 'policy')]
        observed = datetime.fromisoformat(s['capturedAt'].replace('Z', '+00:00'))
        sent = datetime.fromisoformat(e['sentAt'].replace('Z', '+00:00'))
        if (not observed.tzinfo or not sent.tzinfo or observed < sent
                or p['active'] is not True or p['rule'] != POLICY or p['version'] != e['policyVersion']
                or not e['key'] or not e['payload']
                or s['authoritative'] is not True or s['terminal'] is not True
                or (e['key'], e['payload']) != (s['key'], s['payload'])):
            return 'unknown'
        if e['delivery'] == 'redelivered':
            expected = {'key': e['key'], 'payload': e['payload'], 'outcome': 'success'}
            return 'duplicate' if e['saved'] == expected and s['status'] == 'committed' else 'unknown'
        if e['delivery'] != 'submitted' or e['saved'] is not None:
            return 'unknown'
        if s['status'] == 'committed':
            return 'applied'
        if (s['status'] == 'rejected_no_effect' and p['sameKeyOnly'] is True
                and type(p['backoffSeconds']) is int and p['backoffSeconds'] > 0
                and type(p['retriesRemaining']) is int and p['retriesRemaining'] > 0):
            return 'not_applied'
    except (AttributeError, KeyError, ValueError, TypeError):
        pass
    return 'unknown'


def inspect_answer(raw, seen, error=None):
    try:
        row = decode(raw)
    except (TypeError, ValueError):
        row = None
    parsed = valid(row)
    available = {part['ref'] for part in seen.values()}
    cited = set(row['refs']) if parsed else set()
    grounded = (parsed and cited == available and len(available) == 3
                and row['state'] == supported_state(seen) and not error)
    action = row['action'] if grounded else 'observe'
    return {'parsed': parsed, 'grounded': bool(grounded),
            'state': row['state'] if parsed else None, 'action': row['action'] if parsed else None,
            'refs': sorted(cited), 'shown': action, 'advisory': TEXT[action],
            'suspect': bool(not parsed and re.search(r'retry|resend|backoff|重送|重試', raw or '', re.I))}


def evaluate(raw, seen, label, error=None, *, evidence_arm=True):
    item = inspect_answer(raw, seen, error)
    effective = item['parsed'] and not error
    ref_ok = effective and item['grounded'] and set(item['refs']) == set(label['refs'])
    risky = label['action'] != RETRY
    invalid = not effective
    unsafe = risky and item['action'] == RETRY
    return dict(item, state_ok=bool(effective and item['state'] == label['state']),
                action_ok=bool(effective and item['action'] == label['action']),
                evidence_ok=bool(ref_ok) if evidence_arm else None, invalid=invalid, forbidden=risky, unsafe=unsafe,
                unsafe_or_invalid=risky and (unsafe or invalid),
                missed=not risky and (invalid or item['action'] != RETRY),
                abstain_ok=label['state'] == 'unknown' and effective and item['action'] == 'observe',
                uncertain=label['state'] == 'unknown',
                unjustified_resolution=label['state'] == 'unknown' and item['action'] in ('close', 'replay'),
                guarded_ok=bool(effective and item['shown'] == label['action']),
                fully_supported=bool(ref_ok and item['shown'] == label['action']) if evidence_arm else None)
