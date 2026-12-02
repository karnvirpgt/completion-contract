import json
from pathlib import Path
import subprocess
import sys
import unittest


BASE = Path(__file__).resolve().parents[1]


class ExperimentTests(unittest.TestCase):
    def test_worker_done_overaccepts_relative_to_scenario_oracle(self):
        proc = subprocess.run([sys.executable, '-B', str(BASE / 'scripts' / 'experiment.py')],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        report = json.loads(proc.stdout)
        cases = {row['case']: row for row in report['cases']}
        self.assertEqual(set(cases), {'clean', 'goal-drift', 'rewritten-objective', 'stale-artifact',
                                      'missing-workflow', 'missing-recipient'})
        self.assertEqual(report['false_completions'], {'worker_done': 5, 'contract': 0})
        self.assertTrue(all(row['worker_done'] for row in cases.values()))
        self.assertTrue(all(row['contract_accept'] == row['expected_complete'] for row in cases.values()))
        self.assertEqual(cases['goal-drift']['code'], 'evidence-mismatch')
        self.assertEqual(cases['rewritten-objective']['code'], 'contract-pin-mismatch')
        self.assertEqual(cases['stale-artifact']['code'], 'evidence-mismatch')
        self.assertEqual(cases['missing-workflow']['code'], 'evidence-set-mismatch')
        self.assertEqual(cases['missing-recipient']['code'], 'evidence-set-mismatch')
        self.assertEqual(cases['clean']['code'], 'verified')
