#!/usr/bin/env python3
"""Main table: 5 authorization methods on the FULL A/C/D dataset (1.26M rows).

Each method decides whether a task placement (a,c,d) is authorized.
Ground truth comes from the explicit governance policy R (not from observation).
"""
import csv
import gzip
import json
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACD = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'


def main():
    t0 = time.time()

    # ---- Load R (authorization relation) ----
    R = set()
    with gzip.open(ACD / 'acd_authorization.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            R.add((row['a_id'], row['c_id'], row['d_id']))
    print(f'R loaded: {len(R)}', flush=True)

    # ---- Load assets for projections ----
    A_set = set(); C_set = set(); D_set = set()
    AC = set(); AD = set(); CD = set()
    algo_priv = {}
    compute_trust = {}
    data_sens = {}
    with gzip.open(ACD / 'acd_assets_algorithm.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            A_set.add(row['a_id']); algo_priv[row['a_id']] = int(row['privacy_level'])
    with gzip.open(ACD / 'acd_assets_compute.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            C_set.add(row['c_id']); compute_trust[row['c_id']] = int(row['trust_level'])
    with gzip.open(ACD / 'acd_assets_data.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            D_set.add(row['d_id']); data_sens[row['d_id']] = int(row['sensitivity'])
    for a, c, d in R:
        AC.add((a, c)); AD.add((a, d)); CD.add((c, d))
    print(f'projections: A={len(A_set)} C={len(C_set)} D={len(D_set)} '
          f'AC={len(AC)} AD={len(AD)} CD={len(CD)}', flush=True)

    # ---- Build label baseline: modal compute type per algorithm (from train) ----
    algo_c_train = {}
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            if row['split'] == 'train':
                a = row['a_id']; c = row['c_id']
                algo_c_train.setdefault(a, Counter())[c] += 1
    modal_c = {a: ctr.most_common(1)[0][0] for a, ctr in algo_c_train.items()}
    print(f'label baseline: {len(modal_c)} algorithms', flush=True)

    # ---- Evaluate all 1.26M rows ----
    methods = ('none', 'independent', 'pairwise', 'label', 'joint')
    stats = {m: {'tp': 0, 'fn': 0, 'fp': 0, 'tn': 0} for m in methods}
    total = 0
    authorized_total = 0
    unauthorized_total = 0
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            total += 1
            a, c, d = row['a_id'], row['c_id'], row['d_id']
            truth = row['authorized'] == '1'  # True = authorized, False = violation

            if truth:
                authorized_total += 1
            else:
                unauthorized_total += 1

            # Decision rules
            decisions = {
                'none': True,
                'independent': a in A_set and c in C_set and d in D_set,
                'pairwise': (a, c) in AC and (a, d) in AD and (c, d) in CD,
                'label': c == modal_c.get(a),
                'joint': (a, c, d) in R,
            }
            for m in methods:
                if truth:
                    if decisions[m]:
                        stats[m]['tn'] += 1
                    else:
                        stats[m]['fp'] += 1
                else:
                    if decisions[m]:
                        stats[m]['fn'] += 1  # violation passed through
                    else:
                        stats[m]['tp'] += 1  # violation caught

    # ---- Build result table ----
    result = {}
    for m in methods:
        s = stats[m]
        detect = s['tp'] / max(1, unauthorized_total)
        fpr = s['fp'] / max(1, authorized_total)
        prec = s['tp'] / max(1, s['tp'] + s['fp'])
        result[m] = {
            'tp_violation_caught': s['tp'],
            'fn_violation_missed': s['fn'],
            'fp_authorized_rejected': s['fp'],
            'tn_authorized_accepted': s['tn'],
            'detection_rate': round(detect, 6),
            'false_reject_rate': round(fpr, 6),
            'precision': round(prec, 6),
        }

    gates = {
        'G1_joint_exact': result['joint']['tp_violation_caught'] == unauthorized_total and
                          result['joint']['fp_authorized_rejected'] == 0,
        'G2_none_zero': result['none']['tp_violation_caught'] == 0 and
                        result['none']['fp_authorized_rejected'] == 0,
        'G3_decomposition_misses': any(
            result[m]['fn_violation_missed'] > 0 for m in ('independent', 'pairwise', 'label')),
        'G4_label_false_rejects': result['label']['fp_authorized_rejected'] > 0,
        'G5_full_data': total == 1261050,
    }

    summary = {
        'total_rows': total,
        'authorized_placements': authorized_total,
        'unauthorized_placements': unauthorized_total,
        'A': len(A_set), 'C': len(C_set), 'D': len(D_set), 'R_size': len(R),
        'methods': result,
        'gates': gates,
        'all_gates_passed': all(gates.values()),
        'elapsed_sec': round(time.time() - t0, 1),
        'scope': 'full A/C/D dataset (1.26M rows), governance policy R, no sampling',
    }
    (ACD / 'main_table_result.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
