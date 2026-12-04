#!/usr/bin/env python3
import unittest

from point3_evidence import EvidenceNode, EvidenceTask, TemporalCapacityLedger, static_evidence_accept


class Point3Tests(unittest.TestCase):
    def setUp(self):
        self.ledger = TemporalCapacityLedger()
        self.node = EvidenceNode(1, (4, 8, 16), b'test-node-secret')
        self.task = EvidenceTask(7, 1, 1.0, 1.0, 2, 10)
        self.record = self.ledger.issue(self.node, self.task, 0)

    def test_valid_evidence(self):
        self.assertEqual(self.ledger.verify(self.node, self.task, self.record, 0), (True, 'ok'))

    def test_expired_interval(self):
        self.assertEqual(self.ledger.verify(self.node, self.task, self.record, 9)[0], False)

    def test_wrong_task(self):
        other = EvidenceTask(8, 1, 1.0, 1.0, 2, 10)
        self.assertEqual(self.ledger.verify(self.node, other, self.record, 0)[0], False)

    def test_replay_after_renew(self):
        self.ledger.renew(self.node, self.task, 0)
        self.assertEqual(self.ledger.verify(self.node, self.task, self.record, 0)[0], False)

    def test_tampering(self):
        bad = dict(self.record)
        bad['gpu'] = 99
        self.assertEqual(self.ledger.verify(self.node, self.task, bad, 0)[0], False)

    def test_capacity_overcommit(self):
        self.node.allocations.append((2, 0, 4, 8, 16))
        self.assertEqual(self.ledger.verify(self.node, self.task, self.record, 0)[0], False)

    def test_static_baseline_accepts_wrong_task_but_tceb_rejects(self):
        other = EvidenceTask(8, 1, 1.0, 1.0, 2, 10)
        self.assertTrue(static_evidence_accept(self.ledger, self.node, other, self.record, 0))
        self.assertFalse(self.ledger.verify(self.node, other, self.record, 0)[0])


if __name__ == '__main__':
    unittest.main()
