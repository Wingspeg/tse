#!/usr/bin/env python3
"""Run exact and randomized authorization-tensor development checks."""
import json
import random
from pathlib import Path

from point1_auth_tensor import AuthorizationTensor, diagonal_counterexample, evaluate_all_boolean_tensors

HERE = Path(__file__).resolve().parent


def main():
    exhaustive = evaluate_all_boolean_tensors()
    random_rows = []
    rng = random.Random(20261124)
    universe = [(f'a{a}', f'c{c}', f'd{d}') for a in range(3) for c in range(3) for d in range(3)]
    for seed in range(1000):
        allowed = [query for query in universe if rng.random() < 0.5]
        tensor = AuthorizationTensor(allowed)
        report = tensor.gap_report()
        for query in universe:
            assert tensor.joint_accept(query) == (query in allowed)
        random_rows.append({'seed': seed, **report})
    witness = diagonal_counterexample().decision_trace(('a1', 'c1', 'd2'))
    result = {
        'diagonal_witness': witness,
        'exhaustive': {k: v for k, v in exhaustive.items() if k != 'rows'},
        'random': {
            'count': len(random_rows),
            'nondecomposable_count': sum(r['gap_count'] > 0 for r in random_rows),
            'pairwise_gap_policy_count': sum(r['pairwise_gap_count'] > 0 for r in random_rows),
            'total_gap_queries': sum(r['gap_count'] for r in random_rows),
            'joint_exactness_passed': True,
        },
        'algorithm': {
            'membership_complexity': 'O(1) hash lookup per query',
            'gap_enumeration_complexity': 'O(|pi_A| |pi_C| |pi_D|)',
            'security_invariant': 'accept iff (A,C,D) belongs to the explicit authorization relation R',
        },
        'next_step': 'Filter scheduler candidates by the joint relation before privacy or service optimization',
        'scope': 'exact and randomized synthetic authorization policies; not a novelty proof',
    }
    outdir = HERE / 'results'
    outdir.mkdir(exist_ok=True)
    (outdir / 'point1_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    (outdir / 'point1_exhaustive.json').write_text(json.dumps(exhaustive, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
