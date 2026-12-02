#!/usr/bin/env python3
"""Compare a worker's done flag with the actual verifier CLI on local fixtures."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


VERIFY = Path(__file__).with_name('verify.py').resolve()
CASES = ('clean', 'goal-drift', 'rewritten-objective', 'stale-artifact',
         'missing-workflow', 'missing-recipient')
SOURCE = b'5\n7\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path.write_bytes((json.dumps(data, sort_keys=True) + '\n').encode('utf-8'))


def export(source):
    return f'Total: {sum(map(int, source.splitlines()))}\n'.encode('ascii')


def observe(output, inbox, run_export):
    # The reviewer computes expected output separately from the worker's exporter.
    first, second = map(int, SOURCE.splitlines())
    expected = ('Total: %d\n' % (first + second)).encode('ascii')
    workflow_expected = b'Total: 10\n'
    workflow_actual = run_export(b'8\n2\n')
    received = inbox.read_bytes()
    return {
        'outcome': (output == expected, f'Source SHA-256: {sha(SOURCE)}\n'
                    f'Expected {expected!r}; observed {output!r}.\n'),
        'workflow': (workflow_actual == workflow_expected,
                     f'Practice export probe [8, 2]: expected {workflow_expected!r}; '
                     f'observed {workflow_actual!r}.\n'),
        'recipient': (received == output, f'Practice inbox readback: SHA-256 {sha(received)}; '
                      f'candidate SHA-256 {sha(output)}.\n'),
    }


def run_case(root, case):
    bundle, evidence, inbox = (root / name for name in ('bundle', 'evidence', 'practice-inbox'))
    for folder in (bundle, evidence, inbox):
        folder.mkdir(parents=True)
    contract_path = root / 'contract.json'
    contract = {
        'version': 1, 'run_id': case, 'objective': 'Export the sum of the two input values.',
        'scope': 'Use local synthetic files only; exercise the exporter and verify inbox readback.',
        'workers': ['worker'], 'artifacts': {'summary': 'summary.txt'},
        'required_contexts': {'workflow': True, 'recipient': True},
        'gates': {
            'outcome': {'kind': 'outcome', 'verifier': 'reviewer', 'target': 'summary',
                        'criterion': 'Recompute the requested sum from the input and compare output bytes.'},
            'workflow': {'kind': 'workflow', 'verifier': 'observer', 'target': 'practice-export',
                         'criterion': 'Exercise input-to-output using the additional practice sample [8, 2].'},
            'recipient': {'kind': 'recipient', 'verifier': 'observer', 'target': 'practice-inbox',
                          'criterion': 'Read the result from the named local inbox and compare bytes.'},
        },
    }
    write_json(contract_path, contract)
    pin = sha(contract_path.read_bytes())

    # Worker produces an artifact and declares done in every scenario.
    def run_export(source):
        if case == 'goal-drift':
            return f'Count: {len(source.splitlines())}\n'.encode('ascii')
        return export(source)

    artifact = bundle / 'summary.txt'
    artifact.write_bytes(run_export(SOURCE))
    inbox_copy = inbox / 'summary.txt'
    inbox_copy.write_bytes(artifact.read_bytes())
    worker_report = {'done': True}

    # The harness independently rechecks rather than consuming the worker's status.
    candidate = artifact.read_bytes()
    for gate_id, (passed, notes) in observe(candidate, inbox_copy, run_export).items():
        if case == f'missing-{gate_id}':
            continue
        observation = notes.encode('utf-8')
        (evidence / f'{gate_id}.txt').write_bytes(observation)
        gate = contract['gates'][gate_id]
        write_json(evidence / f'{gate_id}.json', {
            'version': 1, 'contract_sha256': pin, 'run_id': case, 'gate_id': gate_id,
            'verifier': gate['verifier'], 'target': gate['target'],
            'verdict': 'pass' if passed else 'fail', 'subjects': {'summary': sha(candidate)},
            'observation_sha256': sha(observation),
        })

    if case == 'stale-artifact':
        artifact.write_bytes(b'Total: 13\n')
    elif case == 'rewritten-objective':
        contract['objective'] = 'Export the count of input values.'
        write_json(contract_path, contract)

    proc = subprocess.run([sys.executable, '-B', str(VERIFY), '--contract', str(contract_path),
                           '--contract-sha256', pin, '--bundle', str(bundle), '--evidence', str(evidence)],
                          capture_output=True, text=True, timeout=10)
    result = json.loads(proc.stdout)
    if (proc.returncode, result.get('status')) not in {(0, 'verified'), (1, 'blocked')}:
        raise RuntimeError(f'Unexpected verifier result in {case}')
    return {'case': case, 'expected_complete': case == 'clean', 'worker_done': worker_report['done'],
            'contract_accept': proc.returncode == 0, 'code': result['code']}


def main():
    with tempfile.TemporaryDirectory(prefix='completion-contract-') as tmp:
        rows = [run_case(Path(tmp) / name, name) for name in CASES]
    false_completions = {
        strategy: sum(row[field] and not row['expected_complete'] for row in rows)
        for strategy, field in (('worker_done', 'worker_done'), ('contract', 'contract_accept'))
    }
    print(json.dumps({'cases': rows, 'false_completions': false_completions}, indent=2, sort_keys=True))
    return 0 if all(row['contract_accept'] == row['expected_complete'] for row in rows) else 1


if __name__ == '__main__':
    raise SystemExit(main())
