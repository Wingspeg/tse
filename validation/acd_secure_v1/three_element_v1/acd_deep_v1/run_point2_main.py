#!/usr/bin/env python3
"""Point 2 main table: privacy leakage of placement policies on FULL real data.

Secret Z = D (data asset). Observation O = (A, C) (what observer sees).
MAP accuracy, conditional CMI, pairwise TV for each policy.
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
OUT = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'


def compute_metrics(joint_counts):
    """joint_counts[(a,c,d)] = count. Returns MAP, CMI, max_pair_TV."""
    # Marginals
    total = sum(joint_counts.values())
    ac_count = Counter()
    d_count = Counter()
    for (a, c, d), n in joint_counts.items():
        ac_count[(a, c)] += n
        d_count[d] += n

    # MAP accuracy: avg over (a,c) of max_d P(d|a,c)
    map_acc = 0.0
    for (a, c), n_ac in ac_count.items():
        best = max(joint_counts.get((a, c, d), 0) for d in d_count)
        map_acc += (n_ac / total) * (best / n_ac)
    map_acc = map_acc / len(ac_count) if ac_count else 0

    # CMI: I(D; A,C) = sum P(a,c,d) log P(a,c,d)/(P(a,c)P(d))
    cmi = 0.0
    for (a, c, d), n in joint_counts.items():
        p_acd = n / total
        p_ac = ac_count[(a, c)] / total
        p_d = d_count[d] / total
        if p_acd > 0 and p_ac > 0 and p_d > 0:
            cmi += p_acd * math.log2(p_acd / (p_ac * p_d))

    # Max pairwise TV: max over d1,d2 of sum_{a,c} |P(a,c|d1)-P(a,c|d2)|/2
    d_list = sorted(d_count)
    ad_given_d = defaultdict(lambda: defaultdict(float))
    for (a, c, d), n in joint_counts.items():
        ad_given_d[d][(a, c)] += n / d_count[d]
    max_tv = 0.0
    for i, d1 in enumerate(d_list):
        for d2 in d_list[i+1:]:
            all_ac = set(ad_given_d[d1]) | set(ad_given_d[d2])
            tv = 0.5 * sum(abs(ad_given_d[d1].get(ac, 0) - ad_given_d[d2].get(ac, 0)) for ac in all_ac)
            max_tv = max(max_tv, tv)

    return {'map_accuracy': round(map_acc, 6), 'cmi_bits': round(cmi, 6), 'max_pair_tv': round(max_tv, 6)}


def main():
    t0 = time.time()

    # Load real placements
    placements = []
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            placements.append((row['a_id'], row['c_id'], row['d_id'], row['authorized'] == '1'))
    print(f'placements loaded: {len(placements)}', flush=True)

    # Build joint distribution from real placements
    real_counts = Counter()
    for a, c, d, _ in placements:
        real_counts[(a, c, d)] += 1

    # Policy 1: deterministic (modal c per (a,d)) → worst privacy
    ad_c = defaultdict(Counter)
    for a, c, d, _ in placements:
        ad_c[(a, d)][c] += 1
    modal_c = {k: v.most_common(1)[0][0] for k, v in ad_c.items()}
    det_counts = Counter()
    for a, c, d, _ in placements:
        det_counts[(a, modal_c.get((a, d), c), d)] += 1

    # Policy 2: URFS (uniform random c) → reference
    c_list = sorted(set(c for _, c, _, _ in placements))
    urfs_counts = Counter()
    for a, c, d, _ in placements:
        for cc in c_list:
            urfs_counts[(a, cc, d)] += 1 / len(c_list)

    # Policy 3: common_cost (modal c per a, ignoring d) → some leakage
    a_c = defaultdict(Counter)
    for a, c, d, _ in placements:
        a_c[a][c] += 1
    a_modal_c = {a: v.most_common(1)[0][0] for a, v in a_c.items()}
    common_counts = Counter()
    for a, c, d, _ in placements:
        common_counts[(a, a_modal_c.get(a, c), d)] += 1

    # JA-BPRP: authorization-filtered randomized placement
    # Only authorized triples; for each task, randomize C among authorized computes
    R = set()
    with gzip.open(ACD / 'acd_authorization.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            R.add((row['a_id'], row['c_id'], row['d_id']))
    # For each (a,d), find authorized computes
    ad_auth_c = defaultdict(set)
    for a, c, d in R:
        ad_auth_c[(a, d)].add(c)
    jabrp_counts = Counter()
    for a, c, d, auth in placements:
        if not auth:
            continue  # JTA filters unauthorized
        auth_cs = ad_auth_c.get((a, d), {c})
        for cc in auth_cs:
            jabrp_counts[(a, cc, d)] += 1 / len(auth_cs)

    # Compute metrics
    methods = {
        'real_placement': real_counts,
        'deterministic': det_counts,
        'URFS_uniform': urfs_counts,
        'common_cost': common_counts,
        'JA_BPRP': jabrp_counts,
    }
    result = {}
    for name, counts in methods.items():
        result[name] = compute_metrics(counts)

    gates = {
        'G1_full_data': len(placements) == 1261050,
        'G2_deterministic_higher_map': result['deterministic']['map_accuracy'] > result['URFS_uniform']['map_accuracy'],
        'G3_urfs_lowest_cmi': result['URFS_uniform']['cmi_bits'] <= result['real_placement']['cmi_bits'],
        'G4_jabrp_lowest_cmi': result['JA_BPRP']['cmi_bits'] <= result['URFS_uniform']['cmi_bits'] + 1e-6,
    }

    summary = {
        'total_placements': len(placements),
        'methods': result,
        'gates': gates,
        'all_gates_passed': all(gates.values()),
        'elapsed_sec': round(time.time() - t0, 1),
        'scope': 'point-2 privacy main table on full real data (1.26M placements)',
    }
    (OUT / 'point2_main_result.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
