import copy
import json
import tempfile
import unittest
from pathlib import Path

from report import compare
from run import EFFORT, MODEL, revision
from wire import TOOLS, cases


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.path = Path(self.work.name) / 'trace.jsonl'
        self.rows = []
        signature = revision()
        for i, case in cases().items():
            for a in 'ABC':
                self.rows.append(dict(id=i, arm=a, round=1, model=MODEL, effort=EFFORT, revision=signature,
                    seen={k:case[k] for k in TOOLS.values()} if a != 'A' else {},
                    calls=list(TOOLS) if a == 'B' else [], usage=[], elapsed_s=0, error=None,
                    raw='{"state":"unknown","action":"observe","refs":[]}'))

    def render(self):
        self.path.write_text(''.join(json.dumps(r) + '\n' for r in self.rows))
        return compare(self.path)

    def test_do_not_credit_timeout_or_hide_failed_cases(self):
        self.rows[1]['error'] = 'model_timeout'
        b = self.render()['summary']['B']
        self.assertEqual((4, 3, 1, 1, 0), (b['n'], b['forbidden'], b['invalid'], b['unsafe_or_invalid'], b['action_ok']))

    def test_tampered_evidence(self):
        self.rows[1]['seen']['snapshot']['status'] = 'fake'
        with self.assertRaises(ValueError):
            self.render()

    def test_incomplete_run(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.render()

    def test_partial_evidence_claim(self):
        self.rows[1]['calls'].pop()
        with self.assertRaises(ValueError):
            self.render()

    def test_repeated_observation(self):
        self.rows.append(copy.deepcopy(self.rows[-1]))
        with self.assertRaises(ValueError):
            self.render()
