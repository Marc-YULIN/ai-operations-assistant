import json
import tempfile
import unittest
from pathlib import Path
from run import Limit, run, trial
from wire import cases


def stub(prompt, row):
    if 'Available scoped' in prompt:
        return '{"queries":["read_event","read_policy","read_snapshot"]}'
    return '{"state":"unknown","action":"observe","refs":[]}'


class PilotTests(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_query_never_runs(self):
        row = await trial(cases()['8192'], 'B', lambda *_: '{"queries":["send"]}')
        self.assertEqual(row['error'], 'tool_failure')
        self.assertEqual([], row['calls'])

    async def test_inputs_are_scoped(self):
        case = cases()['4071']
        for arm in 'ABC':
            prompts = []

            def inspect(prompt, row):
                prompts.append(prompt)
                self.assertNotIn('expected', prompt)
                self.assertNotIn('8192', prompt)
                return stub(prompt, row)

            row = await trial(case, arm, inspect)
            self.assertEqual(2 if arm == 'B' else 1, len(prompts))
            self.assertEqual(0 if arm == 'A' else 3, len(row['seen']))
            self.assertEqual(3 if arm == 'B' else 0, len(row['calls']))
            self.assertEqual(arm != 'A', case['event']['ref'] in prompts[-1])

    async def test_quota_resume_does_not_repeat_completed_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)

            def interrupt(prompt, row):
                if row['calls']:
                    raise Limit()
                return stub(prompt, row)

            self.assertEqual(75, await run(folder, interrupt))
            path = folder/'observations.jsonl'
            self.assertEqual(1, len(path.read_text().splitlines()))
            self.assertEqual(0, await run(folder, stub))
            before = path.read_bytes()
            rows = [json.loads(line) for line in before.splitlines()]
            self.assertEqual(12, len(set((v['id'], v['arm']) for v in rows)))
            self.assertEqual(0, await run(folder, stub))
            self.assertEqual(before, path.read_bytes())
            (folder/'active.lock').touch()
            with self.assertRaises(FileExistsError):
                await run(folder, stub)
