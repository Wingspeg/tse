#!/usr/bin/env python3
"""Negative controls: the zero-policy bug must be caught by the fixture."""
import unittest

import numpy as np

from point2_policy_fixtures import assert_proper, checked_candidates, proper_deterministic


class _Action:
    def __init__(self, key, cost):
        self.key = key
        self.cost = cost


class _Scenario:
    def __init__(self):
        self.actions = [_Action('a0', 1.0), _Action('a1', 2.0), _Action('a2', 3.0),
                        _Action('a3', 1.5), _Action('a4', 2.5), _Action('a5', 0.5)]
        self.supports = [[0, 1, 2], [3, 4], [0, 4, 5], [1, 2, 3]]


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.s = _Scenario()

    def test_zero_policy_rejected(self):
        zero = np.zeros((4, len(self.s.actions)))
        with self.assertRaises(ValueError):
            assert_proper(self.s, zero)

    def test_checked_candidates_rejects_zero(self):
        good = proper_deterministic(self.s)
        with self.assertRaises(ValueError):
            checked_candidates(self.s, [good, np.zeros_like(good)])

    def test_mass_outside_support_rejected(self):
        bad = proper_deterministic(self.s)
        bad[0, 3] = 1.0  # action 3 not in support of z=0
        bad[0, 0] = 0.0
        with self.assertRaises(ValueError):
            assert_proper(self.s, bad)

    def test_negative_mass_rejected(self):
        bad = proper_deterministic(self.s)
        bad[1, 3] = -0.5
        bad[1, 4] = 1.5
        with self.assertRaises(ValueError):
            assert_proper(self.s, bad)

    def test_proper_deterministic_is_valid_and_on_support(self):
        p = proper_deterministic(self.s)
        assert_proper(self.s, p)  # must not raise
        for z, support in enumerate(self.s.supports):
            chosen = int(np.argmax(p[z]))
            self.assertIn(chosen, support)
            # cheapest action in support
            expected = min(support, key=lambda a: (self.s.actions[a].cost, a))
            self.assertEqual(chosen, expected)


if __name__ == '__main__':
    unittest.main()
