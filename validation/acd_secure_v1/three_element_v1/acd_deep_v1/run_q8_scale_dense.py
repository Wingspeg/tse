#!/usr/bin/env python3
"""Q8 right panel, DENSIFIED: intermediate alphabet points for the log-log plot.

Reviewer minor 9: the alphabet-growth panel of fig-scale had only three points,
too few to read a slope on log-log axes. This adds four intermediate grids
INSIDE the same range, so the two endpoints (10,4,100) and (50,10,5000) -- and
therefore every number the prose quotes -- are unchanged.

The generator is copied verbatim from run_strengthened_experiments.py
q8_asset_scalability(): random.Random(42) per grid, ~30% density, projection
timed over the six set comprehensions, lookup timed over 100k queries drawn
from the SAME rng afterwards. Re-running the three original grids must
reproduce R_size 1182 / 61882 / 750530 exactly; that is gated below.

Writes a NEW file. Does not touch strengthened_experiments.json.
"""
import json
import random
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'

GRIDS = [
    (10, 4, 100),      # original endpoint
    (14, 5, 250),      # new
    (20, 5, 600),      # new
    (24, 6, 1433),     # original middle (trace-shaped alphabet)
    (30, 7, 2200),     # new
    (38, 8, 3200),     # new
    (50, 10, 5000),    # original endpoint
]
ORIGINAL = {(10, 4, 100): 1182, (24, 6, 1433): 61882, (50, 10, 5000): 750530}


def measure(n_a, n_c, n_d, reps=5):
    """R is generated once (seed 42, so R_size is deterministic); the two timed
    sections are repeated `reps` times and the MEDIAN is reported, because a
    single wall-clock sample on a loaded workstation varied by 2x between runs.
    """
    rng = random.Random(42)
    R = set()
    for a in range(n_a):
        for c in range(n_c):
            for d in range(n_d):
                if rng.random() < 0.3:
                    R.add((f'a{a}', f'c{c}', f'd{d}'))
    beta_size = n_a * n_c * n_d
    qstate = rng.getstate()   # identical query stream to the original script
    proj, look = [], []
    for _ in range(reps):
        t0 = time.time()
        A = {a for a, _, _ in R}
        C = {c for _, c, _ in R}
        D = {d for _, _, d in R}
        AC = {(a, c) for a, c, _ in R}
        AD = {(a, d) for a, _, d in R}
        CD = {(c, d) for _, c, d in R}
        proj.append(time.time() - t0)
        assert (len(A), len(C), len(D)) == (n_a, n_c, n_d)
        assert beta_size == len(A) * len(C) * len(D)
        rng.setstate(qstate)
        queries = [(f'a{rng.randrange(n_a)}', f'c{rng.randrange(n_c)}',
                    f'd{rng.randrange(n_d)}') for _ in range(100000)]
        t0 = time.time()
        for q in queries:
            _ = q in R
        look.append(time.time() - t0)
    med = lambda v: sorted(v)[len(v) // 2]
    pt, lt = med(proj), med(look)
    return {
        'n_A': n_a, 'n_C': n_c, 'n_D': n_d, 'R_size': len(R),
        'beta_size': beta_size,
        'projection_sec': round(pt, 4),
        'lookup_100k_sec': round(lt, 4),
        'lookup_per_op_us': round(lt / 100000 * 1e6, 2),
        'reps': reps,
        'projection_sec_all': [round(v, 4) for v in proj],
        'lookup_per_op_us_all': [round(v / 100000 * 1e6, 2) for v in look],
        'new_point': (n_a, n_c, n_d) not in ORIGINAL,
    }


def main():
    t0 = time.time()
    rows = [measure(*g) for g in GRIDS]
    gates = {
        'G1_original_R_sizes_reproduced': all(
            r['R_size'] == ORIGINAL[(r['n_A'], r['n_C'], r['n_D'])]
            for r in rows if not r['new_point']),
        'G2_seven_points': len(rows) == 7,
        'G3_R_size_monotone': all(
            rows[i]['R_size'] < rows[i + 1]['R_size']
            for i in range(len(rows) - 1)),
        'G4_endpoints_unchanged': (rows[0]['R_size'], rows[-1]['R_size'])
                                  == (1182, 750530),
    }
    summary = {
        'scope': 'Q8 alphabet-growth panel densified to 7 points inside the '
                 'original range; endpoints and generator identical to '
                 'run_strengthened_experiments.py q8_asset_scalability()',
        'asset_scalability_dense': rows,
        'gates': gates,
        'all_gates_passed': all(gates.values()),
        'elapsed_sec': round(time.time() - t0, 1),
    }
    (OUT / 'q8_scale_dense_result.json').write_text(
        json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()