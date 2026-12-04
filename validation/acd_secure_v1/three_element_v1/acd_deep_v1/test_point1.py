#!/usr/bin/env python3
import unittest

from point1_auth_tensor import AuthorizationTensor, diagonal_counterexample, evaluate_all_boolean_tensors


class Point1Tests(unittest.TestCase):
    def test_diagonal_pairwise_legal_but_joint_illegal(self):
        tensor = diagonal_counterexample()
        query = ('a1', 'c1', 'd2')
        self.assertTrue(tensor.independent_accept(query))
        self.assertTrue(tensor.pairwise_accept(query))
        self.assertFalse(tensor.joint_accept(query))
        self.assertGreater(tensor.gap_report()['pairwise_gap_count'], 0)

    def test_all_boolean_tensors_joint_exact(self):
        result = evaluate_all_boolean_tensors()
        self.assertTrue(result['joint_exactness_passed'])
        self.assertEqual(result['policy_count'], 256)
        self.assertGreater(result['nondecomposable_policy_count'], 0)

    def test_empty_and_full_policy(self):
        empty = AuthorizationTensor([])
        full = AuthorizationTensor([
            ('a1', 'c1', 'd1'), ('a1', 'c1', 'd2'), ('a1', 'c2', 'd1'), ('a1', 'c2', 'd2'),
            ('a2', 'c1', 'd1'), ('a2', 'c1', 'd2'), ('a2', 'c2', 'd1'), ('a2', 'c2', 'd2')])
        self.assertEqual(empty.gap_report()['gap_count'], 0)
        self.assertEqual(full.gap_report()['gap_count'], 0)

    def test_query_tuple_is_not_reordered(self):
        tensor = diagonal_counterexample()
        self.assertFalse(tensor.joint_accept(('c1', 'a1', 'd1')))
        self.assertFalse(tensor.joint_accept(('a1', 'd1', 'c1')))


if __name__ == '__main__':
    unittest.main()
