#!/usr/bin/env python3
"""Temporal-Capacity Evidence Binding (TCEB)."""
from dataclasses import dataclass, field
import hashlib
import hmac
import json


@dataclass
class EvidenceTask:
    task_id: int
    gpu: int
    cpu: float
    memory: float
    duration: int
    deadline: int


@dataclass
class EvidenceNode:
    node_id: int
    capacity: tuple
    secret: bytes
    epoch: int = 0
    allocations: list = field(default_factory=list)

    def free(self, start, end):
        used = [0.0, 0.0, 0.0]
        for finish, start_time, gpu, cpu, memory in self.allocations:
            if finish > start and start_time < end:
                used[0] += gpu
                used[1] += cpu
                used[2] += memory
        return tuple(self.capacity[i] - used[i] for i in range(3))


def _node_id(node):
    return node.node_id if hasattr(node, 'node_id') else node.id


def _node_secret(node):
    return getattr(node, 'secret', f'tceb-node-{_node_id(node)}'.encode())


def _node_epoch(node):
    return getattr(node, 'epoch', 0)


def _node_free(node, start, end):
    if hasattr(node, 'free'):
        return node.free(start, end)
    used = [0.0, 0.0, 0.0]
    for allocation in node.allocations:
        if len(allocation) == 5:
            finish, start_time, gpu, cpu, memory = allocation
        else:
            finish, gpu, cpu, memory = allocation
            start_time = 0
        if finish > start and start_time < end:
            used[0] += gpu
            used[1] += cpu
            used[2] += memory
    return tuple(node.capacity[i] - used[i] for i in range(3)) if hasattr(node, 'capacity') else (
        node.gpu - used[0], node.cpu - used[1], node.memory - used[2])


class TemporalCapacityLedger:
    def _signature(self, node, record):
        canonical = json.dumps(record, sort_keys=True, separators=(',', ':')).encode()
        return hmac.new(_node_secret(node), canonical, hashlib.sha256).hexdigest()

    def issue(self, node, task, now, ttl=8):
        record = {
            'node_id': _node_id(node), 'task_id': task.task_id,
            'interval_start': now, 'interval_end': now + ttl,
            'epoch': _node_epoch(node), 'gpu': task.gpu, 'cpu': task.cpu,
            'memory': task.memory,
        }
        record['signature'] = self._signature(node, record)
        return record

    def renew(self, node, task, now, ttl=8):
        node.epoch = _node_epoch(node) + 1
        return self.issue(node, task, now, ttl)

    def verify(self, node, task, record, now):
        if not isinstance(record, dict):
            return False, 'malformed'
        required = {'node_id', 'task_id', 'interval_start', 'interval_end', 'epoch',
                    'gpu', 'cpu', 'memory', 'signature'}
        if set(record) != required:
            return False, 'fields'
        expected = self._signature(node, {k: record[k] for k in required - {'signature'}})
        if not hmac.compare_digest(record['signature'], expected):
            return False, 'signature'
        if record['node_id'] != _node_id(node):
            return False, 'node'
        if record['task_id'] != task.task_id:
            return False, 'task'
        if record['epoch'] != _node_epoch(node):
            return False, 'replay_epoch'
        if record['interval_start'] > now or record['interval_end'] < now + task.duration:
            return False, 'interval'
        if record['gpu'] < task.gpu or record['cpu'] < task.cpu or record['memory'] < task.memory:
            return False, 'resource_request'
        free = _node_free(node, now, now + task.duration)
        if free[0] < task.gpu or free[1] < task.cpu or free[2] < task.memory:
            return False, 'capacity'
        return True, 'ok'

    def allocate(self, node, task, record, now):
        accepted, reason = self.verify(node, task, record, now)
        if not accepted:
            return False, reason
        node.allocations.append((now + task.duration, now, task.gpu, task.cpu, task.memory))
        return True, 'ok'

    def release(self, now):
        for node in getattr(self, 'nodes', []):
            node.allocations[:] = [x for x in node.allocations if x[0] > now]


def static_evidence_accept(ledger, node, task, record, now):
    """Legacy check: valid signature + expiry, without task/epoch/capacity binding."""
    required = {'node_id', 'task_id', 'interval_start', 'interval_end', 'epoch',
                'gpu', 'cpu', 'memory', 'signature'}
    if set(record) != required:
        return False
    expected = ledger._signature(node, {k: record[k] for k in required - {'signature'}})
    if not hmac.compare_digest(record['signature'], expected):
        return False
    return record['interval_end'] >= now + task.duration
