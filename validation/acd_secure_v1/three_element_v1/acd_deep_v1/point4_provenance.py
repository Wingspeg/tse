#!/usr/bin/env python3
"""Execution Result and Derived-data Binding (ERDB)."""
from dataclasses import dataclass
import hashlib
import hmac
import json


@dataclass(frozen=True)
class TaskBinding:
    task_id: int
    algorithm_id: str
    data_id: str
    compute_id: str
    input_digest: str
    segment_count: int
    secret: bytes


def digest_bytes(value):
    if isinstance(value, bytes):
        return hashlib.sha256(value).hexdigest()
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class ExecutionResultLedger:
    def __init__(self):
        self.heads = {}
        self.segments = {}
        self.derived = {}

    def _sign(self, binding, record):
        canonical = json.dumps(record, sort_keys=True, separators=(',', ':')).encode()
        return hmac.new(binding.secret, canonical, hashlib.sha256).hexdigest()

    def start(self, binding):
        if binding.task_id in self.heads:
            raise ValueError('task already started')
        self.heads[binding.task_id] = binding.input_digest
        self.segments[binding.task_id] = []
        self.derived[binding.task_id] = {}
        return self.heads[binding.task_id]

    def append_segment(self, binding, index, output, compute_id=None):
        if binding.task_id not in self.heads:
            return False, 'not_started'
        expected = len(self.segments[binding.task_id])
        if index != expected:
            return False, 'segment_order'
        if compute_id is not None and compute_id != binding.compute_id:
            return False, 'compute'
        record = {
            'task_id': binding.task_id, 'algorithm_id': binding.algorithm_id,
            'data_id': binding.data_id, 'compute_id': binding.compute_id,
            'segment_index': index, 'previous_digest': self.heads[binding.task_id],
            'output_digest': digest_bytes(output),
        }
        record['signature'] = self._sign(binding, record)
        self.segments[binding.task_id].append(record)
        self.heads[binding.task_id] = record['output_digest']
        return True, record

    def append_derived(self, binding, derived_id, transformation_id, version,
                       parameters, output):
        if binding.task_id not in self.heads:
            return False, 'not_started'
        if derived_id in self.derived[binding.task_id]:
            return False, 'derived_replay'
        parent = self.heads[binding.task_id]
        record = {
            'derived_id': derived_id, 'task_id': binding.task_id,
            'algorithm_id': binding.algorithm_id, 'data_id': binding.data_id,
            'compute_id': binding.compute_id, 'parent_output_digest': parent,
            'transformation_id': transformation_id, 'version': version,
            'parameters_digest': digest_bytes(parameters),
            'output_digest': digest_bytes(output),
        }
        record['signature'] = self._sign(binding, record)
        self.derived[binding.task_id][derived_id] = record
        return True, record

    def release_derived(self, binding, derived_id):
        record = self.derived.get(binding.task_id, {}).get(derived_id)
        if record is None:
            return False, 'missing_derived'
        valid_parents = {binding.input_digest} | {x['output_digest'] for x in self.segments[binding.task_id]}
        if record['parent_output_digest'] not in valid_parents:
            return False, 'derived_parent'
        expected = self._sign(binding, {k: record[k] for k in record if k != 'signature'})
        if not hmac.compare_digest(record['signature'], expected):
            return False, 'derived_signature'
        return True, record

    def release(self, binding, expected_output=None):
        segments = self.segments.get(binding.task_id, [])
        if len(segments) != binding.segment_count:
            return False, 'incomplete'
        if expected_output is not None and self.heads[binding.task_id] != digest_bytes(expected_output):
            return False, 'final_digest'
        for index, record in enumerate(segments):
            if record['segment_index'] != index:
                return False, 'segment_order'
            if index == 0 and record['previous_digest'] != binding.input_digest:
                return False, 'root'
            if index > 0 and record['previous_digest'] != segments[index - 1]['output_digest']:
                return False, 'chain'
            expected = self._sign(binding, {k: record[k] for k in record if k != 'signature'})
            if not hmac.compare_digest(record['signature'], expected):
                return False, 'signature'
        return True, self.heads[binding.task_id]


def static_final_check(binding, ledger, output):
    """Legacy final-output check, without segment-order/lineage validation."""
    if binding.task_id not in ledger.heads:
        return False
    return ledger.heads[binding.task_id] == digest_bytes(output)
