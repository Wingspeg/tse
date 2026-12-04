#!/usr/bin/env python3
"""Exact non-decomposable A/C/D authorization and gap diagnostics."""
from itertools import product


class AuthorizationTensor:
    def __init__(self, allowed):
        self.allowed = {tuple(x) for x in allowed}
        for item in self.allowed:
            if len(item) != 3:
                raise ValueError('Authorization entries must be (A,C,D) triples')

    def joint_accept(self, query):
        return tuple(query) in self.allowed

    def independent_accept(self, query):
        a, c, d = query
        return (any(x[0] == a for x in self.allowed) and
                any(x[1] == c for x in self.allowed) and
                any(x[2] == d for x in self.allowed))

    def pairwise_accept(self, query):
        a, c, d = query
        return (any(x[0] == a and x[1] == c for x in self.allowed) and
                any(x[0] == a and x[2] == d for x in self.allowed) and
                any(x[1] == c and x[2] == d for x in self.allowed))

    def projections(self):
        return ({x[0] for x in self.allowed},
                {x[1] for x in self.allowed},
                {x[2] for x in self.allowed})

    def gap_report(self):
        values = self.projections()
        witnesses = []
        for query in product(*[sorted(x) for x in values]):
            if self.joint_accept(query):
                continue
            independent = self.independent_accept(query)
            pairwise = self.pairwise_accept(query)
            if independent or pairwise:
                witnesses.append({'query': query, 'independent_false_accept': independent,
                                  'pairwise_false_accept': pairwise})
        return {
            'policy_size': len(self.allowed),
            'projection_cartesian_size': len(values[0]) * len(values[1]) * len(values[2]),
            'gap_count': len(witnesses),
            'independent_gap_count': sum(x['independent_false_accept'] for x in witnesses),
            'pairwise_gap_count': sum(x['pairwise_false_accept'] for x in witnesses),
            'witnesses': witnesses,
        }

    def decision_trace(self, query):
        return {
            'query': tuple(query),
            'joint_allowed': self.joint_accept(query),
            'independent_would_accept': self.independent_accept(query),
            'pairwise_would_accept': self.pairwise_accept(query),
        }


def diagonal_counterexample():
    return AuthorizationTensor([
        ('a1', 'c1', 'd1'),
        ('a1', 'c2', 'd2'),
        ('a2', 'c1', 'd2'),
        ('a2', 'c2', 'd1'),
    ])


def evaluate_all_boolean_tensors():
    universe = list(product(('a1', 'a2'), ('c1', 'c2'), ('d1', 'd2')))
    rows = []
    for mask in range(1 << len(universe)):
        allowed = [query for index, query in enumerate(universe) if mask & (1 << index)]
        tensor = AuthorizationTensor(allowed)
        report = tensor.gap_report()
        for query in universe:
            assert tensor.joint_accept(query) == (query in allowed)
        rows.append({'mask': mask, 'policy_size': len(allowed), **report})
    return {
        'policy_count': len(rows),
        'nondecomposable_policy_count': sum(row['gap_count'] > 0 for row in rows),
        'independent_gap_policy_count': sum(row['independent_gap_count'] > 0 for row in rows),
        'pairwise_gap_policy_count': sum(row['pairwise_gap_count'] > 0 for row in rows),
        'max_gap_count': max(row['gap_count'] for row in rows),
        'joint_exactness_passed': True,
        'rows': rows,
    }
