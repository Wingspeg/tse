#!/usr/bin/env python3
import unittest

from point4_provenance import ExecutionResultLedger, TaskBinding, static_final_check


class Point4Tests(unittest.TestCase):
    def setUp(self):
        self.binding = TaskBinding(1, 'algA', 'dataD', 'nodeC', 'root', 2, b'task-secret')
        self.ledger = ExecutionResultLedger()
        self.ledger.start(self.binding)
        self.ledger.append_segment(self.binding, 0, b'segment-0')
        self.ledger.append_segment(self.binding, 1, b'segment-1')

    def test_valid_release(self):
        accepted, _ = self.ledger.release(self.binding, b'segment-1')
        self.assertTrue(accepted)

    def test_segment_replay_rejected(self):
        ledger = ExecutionResultLedger()
        ledger.start(self.binding)
        self.assertEqual(ledger.append_segment(self.binding, 1, b'wrong-order')[0], False)

    def test_tampered_segment_rejected(self):
        self.ledger.segments[self.binding.task_id][0]['output_digest'] = 'tampered'
        self.assertEqual(self.ledger.release(self.binding)[0], False)

    def test_wrong_compute_rejected(self):
        ledger = ExecutionResultLedger()
        ledger.start(self.binding)
        self.assertEqual(ledger.append_segment(self.binding, 0, b'x', compute_id='other')[0], False)

    def test_derived_parent_and_replay(self):
        accepted, record = self.ledger.append_derived(
            self.binding, 'derived-1', 'normalize', 'v1', {'axis': 0}, b'derived')
        self.assertTrue(accepted)
        self.assertTrue(self.ledger.release_derived(self.binding, 'derived-1')[0])
        self.assertEqual(self.ledger.append_derived(
            self.binding, 'derived-1', 'normalize', 'v1', {'axis': 0}, b'derived')[0], False)

    def test_derived_tamper_rejected(self):
        self.ledger.append_derived(self.binding, 'derived-1', 'normalize', 'v1', {}, b'derived')
        self.ledger.derived[self.binding.task_id]['derived-1']['parent_output_digest'] = 'wrong'
        self.assertFalse(self.ledger.release_derived(self.binding, 'derived-1')[0])

    def test_static_check_ignores_chain_tamper_but_erdb_rejects(self):
        self.ledger.segments[self.binding.task_id][0]['previous_digest'] = 'wrong'
        self.assertTrue(static_final_check(self.binding, self.ledger, b'segment-1'))
        self.assertFalse(self.ledger.release(self.binding)[0])


if __name__ == '__main__':
    unittest.main()
