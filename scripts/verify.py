#!/usr/bin/env python3
"""Check a frozen local Completion Contract snapshot; never execute its inputs."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat


JSON_LIMIT = 128 * 1024
OBSERVATION_LIMIT = 1024 * 1024
ARTIFACT_LIMIT = 64 * 1024 * 1024
COUNT_LIMIT = 32
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,63}')
SHA256 = re.compile(r'[0-9a-f]{64}')
COMPONENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}')
RESERVED = re.compile(r'(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])')
CONTRACT_FIELDS = {'version', 'run_id', 'objective', 'scope', 'workers', 'artifacts',
                   'required_contexts', 'gates'}
GATE_FIELDS = {'kind', 'verifier', 'target', 'criterion'}
KINDS = {'outcome', 'workflow', 'recipient', 'review'}
CONTEXTS = {'workflow', 'recipient'}


class Blocked(Exception):
    def __init__(self, code, **details):
        super().__init__(code)
        self.result = {'status': 'blocked', 'code': code, **details}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def object_fields(value, keys):
    return isinstance(value, dict) and value.keys() == keys


def v1(value):
    return isinstance(value, dict) and type(value.get('version')) is int and value['version'] == 1


def identifier(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def text(value):
    return isinstance(value, str) and 0 < len(value) <= 4096 and bool(value.strip())


def portable_path(value):
    return (isinstance(value, str) and 0 < len(value) <= 240
            and all(COMPONENT.fullmatch(part) and not part.endswith('.')
                    and not RESERVED.fullmatch(part.split('.')[0])
                    for part in value.split('/')))


def mapping(value):
    return isinstance(value, dict) and 0 < len(value) <= COUNT_LIMIT and all(map(identifier, value))


def parse_json(raw):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('duplicate key')
            obj[key] = value
        return obj

    def reject_constant(_):
        raise ValueError('non-JSON numeric constant')

    value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=reject_constant)
    # Reject escaped unpaired surrogates as well as malformed UTF-8 bytes.
    json.dumps(value, ensure_ascii=False).encode('utf-8')
    return value


def is_reparse(info):
    return bool(getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def checked_dir(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or is_reparse(info):
        raise ValueError('not a plain directory')
    return path


def open_regular(path, limit):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or is_reparse(info)
            or info.st_nlink != 1 or info.st_size > limit):
        raise ValueError('not a plain file within the size limit')
    return path.open('rb')


def read_small(path, limit):
    with open_regular(path, limit) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('file too large')
    return data


def artifact_hash(root, name):
    parts = name.split('/')
    for part in parts[:-1]:
        root = checked_dir(root / part)
    checksum = hashlib.sha256()
    size = 0
    with open_regular(root / parts[-1], ARTIFACT_LIMIT) as stream:
        for chunk in iter(lambda: stream.read(64 * 1024), b''):
            size += len(chunk)
            if size > ARTIFACT_LIMIT:
                raise ValueError('artifact too large')
            checksum.update(chunk)
    return checksum.hexdigest()


def validate_contract(contract):
    if not (object_fields(contract, CONTRACT_FIELDS) and v1(contract)
            and identifier(contract['run_id']) and text(contract['objective'])
            and text(contract['scope'])):
        raise ValueError('invalid contract fields')
    workers = contract['workers']
    if not (isinstance(workers, list) and 0 < len(workers) <= COUNT_LIMIT
            and all(map(identifier, workers)) and len(set(workers)) == len(workers)):
        raise ValueError('invalid workers')
    artifacts = contract['artifacts']
    if not (mapping(artifacts) and all(map(portable_path, artifacts.values()))
            and len({name.lower() for name in artifacts.values()}) == len(artifacts)):
        raise ValueError('invalid artifact paths')
    contexts = contract['required_contexts']
    if not (object_fields(contexts, CONTEXTS) and all(type(val) is bool for val in contexts.values())):
        raise ValueError('invalid context flags')
    gates = contract['gates']
    if not mapping(gates) or any(RESERVED.fullmatch(key) for key in gates):
        raise ValueError('invalid gate set')
    kinds = set()
    for gate in gates.values():
        if not (object_fields(gate, GATE_FIELDS) and isinstance(gate['kind'], str)
                and gate['kind'] in KINDS and identifier(gate['verifier'])
                and gate['verifier'] not in workers and text(gate['target']) and text(gate['criterion'])):
            raise ValueError('invalid gate')
        kinds.add(gate['kind'])
    if 'outcome' not in kinds or any(required != (kind in kinds) for kind, required in contexts.items()):
        raise ValueError('missing outcome gate or inconsistent context flags')


INPUT_ERRORS = (OSError, ValueError, RecursionError)


def load_contract(path, pin):
    if not SHA256.fullmatch(pin):
        raise Blocked('invalid-pin')
    try:
        raw = read_small(path, JSON_LIMIT)
        if sha(raw) != pin:
            raise Blocked('contract-pin-mismatch')
        contract = parse_json(raw)
        validate_contract(contract)
    except INPUT_ERRORS as exc:
        raise Blocked('invalid-contract') from exc
    return contract


def check_layout(args):
    try:
        bundle = checked_dir(args.bundle).resolve(strict=True)
        evidence = checked_dir(args.evidence).resolve(strict=True)
        contract = args.contract.resolve(strict=False)
        if (bundle == evidence or bundle in evidence.parents or evidence in bundle.parents
                or contract in (bundle, evidence) or {bundle, evidence}.intersection(contract.parents)):
            raise ValueError('overlapping roots')
    except (*INPUT_ERRORS, RuntimeError) as exc:
        raise Blocked('invalid-layout') from exc


def check_evidence(root, gate_id, expected):
    try:
        record = parse_json(read_small(root / f'{gate_id}.json', JSON_LIMIT))
        observation = read_small(root / f'{gate_id}.txt', OBSERVATION_LIMIT)
        if not v1(record) or not observation.decode('utf-8').strip():
            raise ValueError('invalid evidence version or empty observation')
    except INPUT_ERRORS as exc:
        raise Blocked('invalid-evidence', gate=gate_id) from exc
    expected = {**expected, 'observation_sha256': sha(observation)}
    if record != expected:
        fields = sorted(key for key, value in expected.items() if key not in record or record[key] != value)
        raise Blocked('evidence-mismatch', gate=gate_id, fields=fields,
                      unexpected_fields=bool(record.keys() - expected.keys()))


def verify(args):
    check_layout(args)
    contract = load_contract(args.contract, args.contract_sha256)
    gates = contract['gates']
    expected_files = {f'{key}.{ext}' for key in gates for ext in ('json', 'txt')}
    try:
        actual_files = {entry.name for entry in args.evidence.iterdir()}
    except OSError as exc:
        raise Blocked('invalid-layout') from exc
    if actual_files != expected_files:
        raise Blocked('evidence-set-mismatch', missing=sorted(expected_files - actual_files),
                      unexpected_entries=bool(actual_files - expected_files))
    subjects = {}
    for key, path in sorted(contract['artifacts'].items()):
        try:
            subjects[key] = artifact_hash(args.bundle, path)
        except INPUT_ERRORS as exc:
            raise Blocked('invalid-artifact', artifact=key) from exc
    for key, gate in sorted(gates.items()):
        check_evidence(args.evidence, key, {
            'version': 1, 'contract_sha256': args.contract_sha256,
            'run_id': contract['run_id'], 'gate_id': key, 'verifier': gate['verifier'],
            'target': gate['target'], 'verdict': 'pass', 'subjects': subjects,
        })
    return {'status': 'verified', 'code': 'verified', 'run_id': contract['run_id'],
            'contract_sha256': args.contract_sha256, 'subjects': subjects, 'gates': sorted(gates)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--contract', required=True, type=Path)
    parser.add_argument('--contract-sha256', required=True)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = verify(args)
    except Blocked as exc:
        print(json.dumps(exc.result, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
