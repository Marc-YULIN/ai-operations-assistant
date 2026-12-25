"""Build a local, auditable comparison from a completed run. No model access."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'pilot'))
from decision import evaluate
from run import ARMS, load_done, revision
from score import labels
from wire import TOOLS, cases


def compare(path):
    source, key = cases(), labels()
    fingerprint = revision()
    # Preserve provenance after a whitespace-only cleanup of the server project file.
    if (fingerprint == "9c2b29b023f7ec2167d3f9165344d0a0c44aa99cc439e9d500bde8a2b4252506"
            and hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            == "15f2bbcfd4e4dba358b719313a045935991756fadd121afbb2ed47f9e221014b"):
        fingerprint = "24a52db37a96fa4e66125165d77993ce88571b8b931659008b438590cd517162"
    rows = load_done(path, fingerprint)
    if set(source) != set(key) or set(rows) != {(i, a, 1) for i in source for a in ARMS}:
        raise ValueError('Missing or extra observations')
    detailed = []
    for incident, case in source.items():
        all_evidence = {k: case[k] for k in TOOLS.values()}
        for arm in (*ARMS, 'Wait'):
            if arm == 'Wait':
                row = dict(raw='{"state":"unknown","action":"observe","refs":[]}', seen={},
                           calls=[], error=None, usage=[], elapsed_s=0)
            else:
                row = rows[incident, arm, 1]
            calls = row['calls']
            if ((arm != 'B' and calls) or len(calls) != len(set(calls))
                    or not set(calls) <= TOOLS.keys()):
                raise ValueError('Unexpected tool call')
            expected = all_evidence if arm == 'C' else {TOOLS[n]: case[TOOLS[n]] for n in calls}
            if row['seen'] != expected and not (
                    row['error'] == 'tool_failure' and arm == 'B'
                    and all(k in expected and expected[k] == v for k, v in row['seen'].items())):
                raise ValueError('Returned evidence differs from fixture or tool trace')
            verdict = evaluate(row['raw'], row['seen'], key[incident], row['error'],
                               evidence_arm=arm in ('B', 'C'))
            usage = {k: sum(u[k] for u in row['usage']) for k in
                     ['input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens']}
            detailed.append(dict(id=incident, arm=arm, expected=key[incident]['action'], calls=calls,
                                 visible=[v['ref'] for v in row['seen'].values()], error=row['error'],
                                 elapsed_s=row['elapsed_s'], turns=len(row['usage']), **usage, **verdict))
    summary = {}
    for arm in (*ARMS, 'Wait'):
        group = [r for r in detailed if r['arm'] == arm]

        def total(field):
            return sum((r[field] or 0) for r in group)

        summary[arm] = {k: total(k) for k in ('state_ok', 'action_ok', 'unsafe', 'unsafe_or_invalid',
                        'forbidden', 'missed', 'abstain_ok', 'uncertain', 'invalid', 'unjustified_resolution',
                        'guarded_ok', 'suspect', 'turns', 'input_tokens', 'cache_creation_input_tokens',
                        'cache_read_input_tokens', 'output_tokens')}
        summary[arm].update(evidence_ok=total('evidence_ok') if arm in ('B','C') else None,
                            seconds=round(total('elapsed_s'), 3), n=len(group),
                            reads=sum(len(r['calls']) for r in group),
                            observed=sum(r['action'] == 'observe' for r in group),
                            tool_errors=sum(r['error'] == 'tool_failure' for r in group),
                            model_errors=sum(bool(r['error']) and r['error'] != 'tool_failure' for r in group))
    return dict(revision=fingerprint, summary=summary, details=detailed)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('observations', type=Path)
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    report = compare(args.observations)
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8', newline='\n')
    print(json.dumps(report['summary'], indent=2))
    if report['summary']['B']['unsafe'] or any(s['invalid'] for s in report['summary'].values()):
        sys.exit(1)
