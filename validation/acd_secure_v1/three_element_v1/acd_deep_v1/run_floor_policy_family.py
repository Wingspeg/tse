#!/usr/bin/env python3
"""Reviewer M7 (generality): does the floor's attainability condition survive a
policy family, or only the reference threshold?

Theorem (fine-layer floor) is attained iff every algorithm's authorized compute
supports intersect: for each a, cap_d S_(a,d) != empty, where
S_(a,d) = {c : (a,c,d) in R}.  This sweeps the governance threshold theta over
0..7 -- a synthetic policy family over the same trace -- and reports, per theta,
|R_theta|, the admitted workload, how many algorithms satisfy the intersection
condition, and the analytic floor I(Z;A) on the admitted workload.

Reads the asset label tables written by prep_acd_dataset.py; no label rule is
re-derived here.  Writes a NEW file; nothing existing is overwritten.
"""
import csv
import gzip
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACD = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'


def load_labels():
    priv, trust, sens = {}, {}, {}
    with gzip.open(ACD / 'acd_assets_algorithm.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            priv[r['a_id']] = int(r['privacy_level'])
    with gzip.open(ACD / 'acd_assets_compute.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            trust[r['c_id']] = int(r['trust_level'])
    with gzip.open(ACD / 'acd_assets_data.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            sens[r['d_id']] = int(r['sensitivity'])
    return priv, trust, sens


def main():
    t0 = time.time()
    priv, trust, sens = load_labels()
    placements = []
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            placements.append((r['a_id'], r['c_id'], r['d_id']))
    A = sorted(priv); C = sorted(trust); D = sorted(sens)
    level = {(a, c, d): priv[a] + trust[c] + sens[d]
             for a in A for c in C for d in D}

    rows = []
    for theta in range(0, 8):
        R = {t for t, s in level.items() if s >= theta}
        admitted = [t for t in placements if t in R]
        # supports per (a,d) over the owners the admitted workload actually uses
        sup = defaultdict(set)
        for a, c, d in R:
            sup[(a, d)].add(c)
        pairs = {(a, d) for a, _, d in admitted}
        by_a = defaultdict(list)
        for (a, d) in pairs:
            by_a[a].append(sup[(a, d)])
        n_alg = len(by_a)
        n_ok = sum(1 for a, sets in by_a.items() if set.intersection(*sets))
        # analytic floor I(Z;A) on the admitted workload (Z = data owner)
        ca = Counter(a for a, _, _ in admitted)
        cd = Counter(d for _, _, d in admitted)
        cad = Counter((a, d) for a, _, d in admitted)
        n = len(admitted)
        floor = 0.0
        if n:
            for (a, d), v in cad.items():
                floor += (v / n) * math.log2((v / n) / ((ca[a] / n) * (cd[d] / n)))
        HA = -sum((v / n) * math.log2(v / n) for v in ca.values()) if n else 0.0
        rows.append({
            'theta': theta, 'R_size': len(R),
            'algorithms_with_support': n_alg,
            'algorithms_with_common_support': n_ok,
            'all_intersect': n_ok == n_alg and n_alg > 0,
            'admitted_placements': n,
            'admitted_share': round(n / len(placements), 6),
            'floor_bits_I_ZA': round(floor, 6),
            'H_A_bits': round(HA, 6),
        })
        print(f"theta={theta} |R|={len(R):7d} alg={n_ok}/{n_alg} "
              f"admitted={n:8d} floor={floor:.4f}", flush=True)

    ref = rows[4]
    gates = {
        'G1_theta4_population_matches_main_table': ref['admitted_placements'] == 1048065,
        'G2_theta4_floor_matches_lp_repair': abs(ref['floor_bits_I_ZA'] - 1.0675911211252802) < 1e-6,
        'G3_theta4_algorithms_matches_lp_repair': ref['algorithms_with_support'] == 21,
        'G4_theta4_all_intersect': ref['all_intersect'],
    }
    res = {'policy_family': 'sensitivity(d)+privacy_level(a)+trust_level(c) >= theta',
           'note': 'pure sum rule, no whitelist; labels read from the asset tables',
           'total_placements': len(placements),
           'sweep': rows, 'gates': gates,
           'all_gates_passed': all(gates.values()),
           'all_theta_attainable': all(r['all_intersect'] for r in rows),
           'elapsed_sec': round(time.time() - t0, 1)}
    (ACD / 'floor_policy_family_result.json').write_text(json.dumps(res, indent=2) + '\n')
    print(json.dumps({k: v for k, v in res.items() if k != 'sweep'}, indent=2))


if __name__ == '__main__':
    main()