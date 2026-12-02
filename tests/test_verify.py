import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'verify.py'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True) + '\n', encoding='utf-8')


class VerifierTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bundle = self.root / 'bundle'
        self.bundle.mkdir()
        self.evidence = self.root / 'evidence'
        self.evidence.mkdir()
        self.contract_path = self.root / 'contract.json'
        self.artifact = self.bundle / 'summary.txt'
        self.artifact.write_bytes(b'Total: 12\n')
        self.contract = {
            'version': 1, 'run_id': 'run-001', 'objective': 'Summarize the synthetic input.',
            'scope': 'Produce the summary and read it back from the practice inbox.',
            'workers': ['builder'], 'artifacts': {'summary': 'summary.txt'},
            'required_contexts': {'workflow': True, 'recipient': True},
            'gates': {
                'total': {'kind': 'outcome', 'verifier': 'reviewer', 'target': 'summary',
                          'criterion': 'Recalculate the total from the source and compare.'},
                'flow': {'kind': 'workflow', 'verifier': 'observer', 'target': 'practice-export',
                         'criterion': 'Exercise input-to-output on the sample.'},
                'receipt': {'kind': 'recipient', 'verifier': 'observer', 'target': 'practice-inbox',
                            'criterion': 'Read back the identical output at the assigned inbox.'},
            },
        }
        write_json(self.contract_path, self.contract)
        self.pin = digest(self.contract_path.read_bytes())
        for gate_id, gate in self.contract['gates'].items():
            payload = f'Synthetic independent observation for {gate_id}.\n'.encode()
            (self.evidence / f'{gate_id}.txt').write_bytes(payload)
            write_json(self.evidence / f'{gate_id}.json', {
                'version': 1, 'contract_sha256': self.pin, 'run_id': self.contract['run_id'],
                'gate_id': gate_id, 'verifier': gate['verifier'], 'target': gate['target'],
                'verdict': 'pass', 'subjects': {'summary': digest(self.artifact.read_bytes())},
                'observation_sha256': digest(payload),
            })

    def run_cli(self, expected, code, *extra):
        proc = subprocess.run([
            sys.executable, '-B', str(SCRIPT), '--contract', str(self.contract_path),
            '--contract-sha256', self.pin, '--bundle', str(self.bundle),
            '--evidence', str(self.evidence), *extra,
        ], capture_output=True, text=True, timeout=10, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertEqual(proc.returncode, expected, proc.stderr or proc.stdout)
        data = json.loads(proc.stdout)
        self.assertEqual(data['code'], code)
        return proc.stdout

    def test_clean_independent_evidence_passes(self):
        self.run_cli(0, 'verified')

    def repin(self):
        write_json(self.contract_path, self.contract)
        self.pin = digest(self.contract_path.read_bytes())
        for evidence in self.evidence.glob('*.json'):
            self.edit_evidence(evidence.stem, contract_sha256=self.pin)

    def edit_evidence(self, gate, **updates):
        path = self.evidence / f'{gate}.json'
        evidence = json.loads(path.read_text(encoding='utf-8'))
        evidence.update(updates)
        write_json(path, evidence)

    def test_objective_drift_blocks_even_if_worker_rewrites_contract(self):
        self.contract['objective'] = 'Produce an unrelated chart.'
        write_json(self.contract_path, self.contract)
        self.run_cli(1, 'contract-pin-mismatch')

    def test_changed_artifact_invalidates_old_evidence(self):
        self.artifact.write_bytes(b'Total: 13\n')
        self.run_cli(1, 'evidence-mismatch')

    def test_missing_recipient_document_blocks(self):
        (self.evidence / 'receipt.json').unlink()
        self.run_cli(1, 'evidence-set-mismatch')

    def test_extra_evidence_blocks(self):
        (self.evidence / 'extra.txt').touch()
        self.run_cli(1, 'evidence-set-mismatch')

    def test_omitting_required_recipient_gate_blocks_even_in_pinned_contract(self):
        del self.contract['gates']['receipt']
        self.repin()
        self.run_cli(1, 'invalid-contract')

    def test_omitting_required_workflow_gate_blocks_even_in_pinned_contract(self):
        del self.contract['gates']['flow']
        self.repin()
        self.run_cli(1, 'invalid-contract')

    def test_worker_cannot_be_pinned_as_verifier(self):
        self.contract['gates']['receipt']['verifier'] = 'builder'
        self.repin()
        self.edit_evidence('receipt', verifier='builder')
        self.run_cli(1, 'invalid-contract')

    def test_wrong_recipient_blocks(self):
        self.edit_evidence('receipt', target='other-inbox')
        self.run_cli(1, 'evidence-mismatch')

    def test_previous_run_binding_blocks(self):
        self.edit_evidence('total', run_id='old-run')
        self.run_cli(1, 'evidence-mismatch')

    def test_workflow_failure_blocks(self):
        self.edit_evidence('flow', verdict='fail')
        self.run_cli(1, 'evidence-mismatch')

    def test_empty_observation_with_matching_hash_blocks(self):
        (self.evidence / 'total.txt').write_bytes(b' \n')
        self.edit_evidence('total', observation_sha256=digest(b' \n'))
        self.run_cli(1, 'invalid-evidence')

    def test_post_review_observation_edit_blocks(self):
        (self.evidence / 'total.txt').write_bytes(b'A different observation.\n')
        self.run_cli(1, 'evidence-mismatch')

    def test_duplicate_contract_keys_block_even_if_pinned(self):
        raw = self.contract_path.read_bytes().replace(b'{', b'{"version":0,', 1)
        self.contract_path.write_bytes(raw)
        self.pin = digest(raw)
        self.run_cli(1, 'invalid-contract')

    def test_boolean_version_is_not_integer_version(self):
        self.edit_evidence('total', version=True)
        self.run_cli(1, 'invalid-evidence')

    def test_symlink_deliverable_blocks(self):
        outside = self.root / 'outside.txt'
        outside.write_bytes(self.artifact.read_bytes())
        self.artifact.unlink()
        self.artifact.symlink_to(outside)
        self.run_cli(1, 'invalid-artifact')

    def test_traversal_deliverable_blocks_even_if_pinned(self):
        self.contract['artifacts']['summary'] = '../bundle/summary.txt'
        self.repin()
        self.run_cli(1, 'invalid-contract')

    def test_symlinked_evidence_root_blocks(self):
        link = self.root / 'evidence-link'
        link.symlink_to(self.evidence, target_is_directory=True)
        self.run_cli(1, 'invalid-layout', '--evidence', str(link))

    def test_missing_artifact_blocks(self):
        self.artifact.unlink()
        self.run_cli(1, 'invalid-artifact')

    def test_oversized_observation_blocks(self):
        (self.evidence / 'total.txt').write_bytes(b'x' * (1024 * 1024 + 1))
        self.run_cli(1, 'invalid-evidence')

    def test_no_workflow_or_recipient_gate_needed_for_local_outcome(self):
        for gate in ('flow', 'receipt'):
            del self.contract['gates'][gate]
            for ext in ('json', 'txt'):
                (self.evidence / f'{gate}.{ext}').unlink()
        self.contract['required_contexts'] = {'workflow': False, 'recipient': False}
        self.repin()
        self.run_cli(0, 'verified')

    def test_success_output_is_deterministic(self):
        self.assertEqual(self.run_cli(0, 'verified'), self.run_cli(0, 'verified'))

    def test_all_artifact_hashes_are_required_in_each_gate(self):
        self.contract['artifacts']['additional'] = 'second.txt'
        (self.bundle / 'second.txt').write_bytes(b'Metadata\n')
        self.repin()
        self.run_cli(1, 'evidence-mismatch')

    def test_reserved_gate_id_blocks_even_if_pinned(self):
        self.contract['gates']['con'] = self.contract['gates'].pop('total')
        self.repin()
        self.run_cli(1, 'invalid-contract')
