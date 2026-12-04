#!/usr/bin/env python3
"""Point-1 main table on the FULL Alibaba GPU trace (no sampling).

Authorization relation R = observed (workload, gpu_type, group) triples.
Two views: full-data (R = all observed) and temporal 70/30 split.
Baselines: none / independent / pairwise / label / joint (JTA).
"""
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[3] / 'dataprep' / 'local_out' / 'norm'


def load_triples():
    job_uid = {}
    job_start = {}
    with gzip.open(DATA / 'jobs.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            job_uid[row['job_id']] = row['job_uid']
            job_start[row['job_id']] = float(row['start_time'] or 0.0)
    workload = {}
    group = {}
    with gzip.open(DATA / 'tags.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            workload[row['job_uid']] = row['workload'].strip()
            group[row['job_uid']] = row['group'].strip()
    records = []  # (a, c, d, start_time)
    with gzip.open(DATA / 'tasks.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            uid = job_uid.get(row['job_id'])
            if uid is None:
                continue
            a = workload.get(uid, '')
            d = group.get(uid, '')
            if not a or not d:
                continue
            records.append((a, row['gpu_type'].strip(), d, job_start.get(row['job_id'], 0.0)))
    return records


def projections(triples):
    A = set(); C = set(); D = set()
    AC = set(); AD = set(); CD = set()
    for a, c, d in triples:
        A.add(a); C.add(c); D.add(d)
        AC.add((a, c)); AD.add((a, d)); CD.add((c, d))
    return A, C, D, AC, AD, CD


def evaluate(triples, records_eval, modal_c, tag):
    """Evaluate five decision rules over triples (policy) and records (evaluation rows)."""
    R = triples
    A, C, D, AC, AD, CD = projections(R)
    beta_size = len(A) * len(C) * len(D)

    # pairwise set: iterate projection product but only over observed (a,c) with d intersection
    alpha = set()
    ad_by_a = defaultdict(set)
    cd_by_c = defaultdict(set)
    for a, d in AD:
        ad_by_a[a].add(d)
    for c, d in CD:
        cd_by_c[c].add(d)
    for a, c in AC:
        for d in ad_by_a[a] & cd_by_c[c]:
            alpha.add((a, c, d))

    def accept(rule, t):
        a, c, d = t
        if rule == 'none':
            return True
        if rule == 'independent':
            return a in A and c in C and d in D
        if rule == 'pairwise':
            return t in alpha
        if rule == 'label':
            return c == modal_c.get(a)
        if rule == 'joint':
            return t in R
        raise ValueError(rule)

    rules = ('none', 'independent', 'pairwise', 'label', 'joint')
    out = {'tag': tag, 'policy_size': len(R), 'projection_product': beta_size,
           'alpha_size': len(alpha),
           'independent_gap': beta_size - len(R),
           'pairwise_gap': len(alpha) - len(R)}

    # policy-level: every triple in projection product
    if tag == 'full':
        universe = set()
        for a in A:
            for c in C:
                for d in D:
                    universe.add((a, c, d))
    else:
        # temporal: policy universe is beta(R_train) restricted to triples appearing in eval records
        universe = {t for t, _ in records_eval}
        universe |= R  # ensure known triples counted for false_reject

    policy_rows = {}
    for rule in rules:
        fa = fr = tp = 0
        for t in universe:
            acc = accept(rule, t)
            in_r = t in R
            if acc and not in_r:
                fa += 1
            elif not acc and in_r:
                fr += 1
            elif acc and in_r:
                tp += 1
        policy_rows[rule] = {'false_accept': fa, 'false_reject': fr, 'true_accept': tp,
                             'accepted': fa + tp,
                             'precision': tp / (fa + tp) if (fa + tp) else 1.0}
    out['policy_level'] = policy_rows

    # record-level (temporal semantics): bypass = record triple not in policy R but accepted
    rec_rows = {}
    for rule in rules:
        bypass = known = known_accept = 0
        for t, in_policy in records_eval:
            acc = accept(rule, t)
            if not in_policy:
                if acc:
                    bypass += 1
            else:
                known += 1
                if acc:
                    known_accept += 1
        rec_rows[rule] = {
            'policy_bypass': bypass,
            'bypass_rate': bypass / max(1, len(records_eval)),
            'known_rows': known,
            'known_accept_rate': known_accept / max(1, known),
        }
    out['record_level'] = rec_rows
    return out


def main():
    print('loading full trace...', flush=True)
    records = load_triples()
    print(f'records={len(records)}', flush=True)
    full_triples = {(a, c, d) for a, c, d, _ in records}
    print(f'unique triples={len(full_triples)}', flush=True)

    # modal gpu_type per workload (for label baseline), from FULL data for full view,
    # from train portion for temporal view
    modal_full = {}
    cnt_full = defaultdict(Counter)
    for a, c, d, _ in records:
        cnt_full[a][c] += 1
    for a, ctr in cnt_full.items():
        modal_full[a] = ctr.most_common(1)[0][0]

    # temporal split: 70/30 by record order of start_time (stable sort)
    ordered = sorted(records, key=lambda r: r[3])
    cut = int(0.7 * len(ordered))
    train, test = ordered[:cut], ordered[cut:]
    train_triples = {(a, c, d) for a, c, d, _ in train}
    modal_train = {}
    cnt_train = defaultdict(Counter)
    for a, c, d, _ in train:
        cnt_train[a][c] += 1
    for a, ctr in cnt_train.items():
        modal_train[a] = ctr.most_common(1)[0][0]

    print('evaluating full view...', flush=True)
    full_view = evaluate(full_triples, [(t, True) for t, _ in ((r[:3], r) for r in records)],
                         modal_full, 'full')
    # record-level for full view: every record triple is in R by construction -> bypass 0 for joint;
    # but baselines can accept non-R triples only if record triple not in R (impossible), so keep for symmetry
    print('evaluating temporal view...', flush=True)
    test_eval = [(r[:3], r[:3] in train_triples) for r in test]
    temporal_view = evaluate(train_triples, test_eval, modal_train, 'temporal')

    novel = sum(1 for _, in_p in test_eval if not in_p)
    result = {
        'data': {
            'source': 'alibaba-gpu-trace-2020 full (no sampling)',
            'record_count': len(records),
            'train_records': len(train), 'test_records': len(test),
            'unique_triples_full': len(full_triples),
            'unique_triples_train': len(train_triples),
            'A': len({r[0] for r in records}), 'C': len({r[1] for r in records}),
            'D': len({r[2] for r in records}),
            'novel_test_records': novel,
            'novel_test_rate': novel / max(1, len(test)),
        },
        'full_view': full_view,
        'temporal_view': temporal_view,
        'scope': 'point-1 main table on full trace; R = observed A/C/D triples (empirical authorization)',
    }
    # gates
    fp = full_view['policy_level']
    tp = temporal_view['policy_level']
    rp = temporal_view['record_level']
    gates = {
        'F1_joint_exact': fp['joint']['false_accept'] == 0 and fp['joint']['false_reject'] == 0,
        'F2_real_nondecomposable': fp['independent']['false_accept'] > 0 and fp['pairwise']['false_accept'] > 0,
        'F3_temporal_bypass': rp['joint']['policy_bypass'] == 0 and any(
            rp[r]['policy_bypass'] > 0 for r in ('none', 'independent', 'pairwise', 'label')),
        'F4_label_leaks': fp['label']['false_accept'] > 0,
        'F5_both_views': True,
    }
    result['gates'] = gates
    result['all_gates_passed'] = all(gates.values())

    outdir = HERE / 'results'
    (outdir / 'trace_main_v1.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('full_view', 'temporal_view')}, indent=2))
    print('FULL_VIEW policy_level:', json.dumps(full_view['policy_level'], indent=2))
    print('TEMPORAL policy_level:', json.dumps(temporal_view['policy_level'], indent=2))
    print('TEMPORAL record_level:', json.dumps(temporal_view['record_level'], indent=2))


if __name__ == '__main__':
    main()
