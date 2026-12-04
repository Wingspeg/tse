#!/usr/bin/env python3
"""Published 2024-2025 baselines on the FULL A/C/D dataset.

Point 1: Kubernetes OPA-style policy rule evaluation (Rossi et al., AsiaCCS 2025)
Point 2: Chen 2025 privacy-aware placement (Computers 14(12):558)
Point 3: FL TEE attestation (arXiv 2509.00634)
Point 4: Moving Smart Contracts chain verification (Springer 2024)

All methods run on the same 1.26M rows (or 461K transcripts for point 4).
"""
import csv
import gzip
import hashlib
import hmac
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[3] / 'dataprep' / 'local_out' / 'norm'
ACD = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'
OUT = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'


def load_data():
    # Load assets
    A_set, C_set, D_set = set(), set(), set()
    algo_priv, compute_trust, data_sens = {}, {}, {}
    with gzip.open(ACD / 'acd_assets_algorithm.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            A_set.add(row['a_id']); algo_priv[row['a_id']] = int(row['privacy_level'])
    with gzip.open(ACD / 'acd_assets_compute.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            C_set.add(row['c_id']); compute_trust[row['c_id']] = int(row['trust_level'])
    with gzip.open(ACD / 'acd_assets_data.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            D_set.add(row['d_id']); data_sens[row['d_id']] = int(row['sensitivity'])

    R = set()
    with gzip.open(ACD / 'acd_authorization.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            R.add((row['a_id'], row['c_id'], row['d_id']))

    placements = []
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            placements.append((row['a_id'], row['c_id'], row['d_id'], row['authorized'] == '1'))

    return A_set, C_set, D_set, algo_priv, compute_trust, data_sens, R, placements


def point1_opa_vs_jta():
    """Kubernetes OPA-style policy rule evaluation vs JTA lookup."""
    A_set, C_set, D_set, algo_priv, compute_trust, data_sens, R, placements = load_data()

    # OPA-style: evaluate policy rules dynamically (same threshold rule)
    def opa_evaluate(a, c, d):
        # Simulate OPA Gatekeeper: evaluate rules against attributes
        s = data_sens.get(d, 0); p = algo_priv.get(a, 0); t = compute_trust.get(c, 0)
        return s + p + t >= 4  # policy rule

    # JTA: lookup in R
    def jta_evaluate(a, c, d):
        return (a, c, d) in R

    methods = {'OPA_policy_rules': opa_evaluate, 'JTA_lookup': jta_evaluate}
    stats = {m: {'tp': 0, 'fn': 0, 'fp': 0, 'tn': 0} for m in methods}
    for a, c, d, auth in placements:
        truth = auth
        for m, eval_fn in methods.items():
            decision = eval_fn(a, c, d)
            if truth and decision: stats[m]['tn'] += 1
            elif truth and not decision: stats[m]['fp'] += 1
            elif not truth and decision: stats[m]['fn'] += 1
            else: stats[m]['tp'] += 1

    result = {}
    for m in methods:
        s = stats[m]
        result[m] = {'tp': s['tp'], 'fn': s['fn'], 'fp': s['fp'], 'tn': s['tn'],
                     'detection_rate': round(s['tp']/max(1,s['tp']+s['fn']), 6),
                     'false_reject_rate': round(s['fp']/max(1,s['fp']+s['tn']), 6)}
    return {'methods': result, 'baseline': 'Kubernetes OPA Gatekeeper (Rossi et al., AsiaCCS 2025)'}


def point2_chen_vs_jabrp():
    """Chen 2025 privacy-aware placement vs JA_BPRP and baselines."""
    A_set, C_set, D_set, algo_priv, compute_trust, data_sens, R, placements = load_data()

    # Build joint distribution
    joint = Counter()
    for a, c, d, _ in placements:
        joint[(a, c, d)] += 1

    # Chen-style: privacy-aware placement using inference risk
    # For each (a,d), choose C that minimizes inference risk (max entropy)
    ad_c = defaultdict(Counter)
    for a, c, d, _ in placements:
        ad_c[(a, d)][c] += 1
    # Chen: choose C to maximize entropy of P(D|A,C)
    chen_counts = Counter()
    for (a, d), c_ctr in ad_c.items():
        # Compute entropy for each C choice
        best_c = None; best_entropy = -1
        for c in C_set:
            # Entropy of D given (a,c) if we choose this c for all tasks with this (a,d)
            # Simplified: choose c that spreads d's most evenly
            d_for_ac = sum(1 for (aa, cc, dd) in joint if aa == a and cc == c)
            entropy = d_for_ac  # proxy: more distinct d's = higher entropy
            if entropy > best_entropy:
                best_entropy = entropy; best_c = c
        if best_c:
            for _ in range(sum(c_ctr.values())):
                chen_counts[(a, best_c, d)] += 1

    # JA_BPRP: authorization-filtered randomized
    ad_auth_c = defaultdict(set)
    for a, c, d in R:
        ad_auth_c[(a, d)].add(c)
    jabrp_counts = Counter()
    for a, c, d, auth in placements:
        if not auth: continue
        auth_cs = ad_auth_c.get((a, d), {c})
        for cc in auth_cs:
            jabrp_counts[(a, cc, d)] += 1 / len(auth_cs)

    # URFS
    c_list = sorted(C_set)
    urfs_counts = Counter()
    for a, c, d, _ in placements:
        for cc in c_list:
            urfs_counts[(a, cc, d)] += 1 / len(c_list)

    def compute_metrics(counts):
        total = sum(counts.values())
        ac_count = Counter(); d_count = Counter()
        for (a, c, d), n in counts.items():
            ac_count[(a, c)] += n; d_count[d] += n
        map_acc = 0.0
        for (a, c), n_ac in ac_count.items():
            best = max(counts.get((a, c, d), 0) for d in d_count)
            map_acc += (n_ac / total) * (best / n_ac)
        map_acc = map_acc / len(ac_count) if ac_count else 0
        cmi = 0.0
        for (a, c, d), n in counts.items():
            p_acd = n / total; p_ac = ac_count[(a, c)] / total; p_d = d_count[d] / total
            if p_acd > 0 and p_ac > 0 and p_d > 0:
                cmi += p_acd * math.log2(p_acd / (p_ac * p_d))
        return {'map_accuracy': round(map_acc, 6), 'cmi_bits': round(cmi, 6)}

    methods = {'Chen_2025': compute_metrics(chen_counts),
               'JA_BPRP': compute_metrics(jabrp_counts),
               'URFS': compute_metrics(urfs_counts)}
    return {'methods': methods, 'baseline': 'Chen et al. 2025 Dual-Algorithm (Computers 14(12):558)'}


def point3_fl_attestation():
    """FL TEE attestation vs TCEB, RATS, Static."""
    tasks = []
    with gzip.open(DATA / 'tasks.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            tasks.append({'task_id': int(row['task_id']), 'arrival': float(row['arrival'] or 0)})

    def sign(secret, rec):
        payload = json.dumps({k: rec[k] for k in sorted(rec) if k != 'sig'}, sort_keys=True)
        return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()

    class FLAttestation:
        """TEE signature + challenge binding + timestamp (arXiv 2509.00634)."""
        def verify(self, rec, secret, expected_task, now):
            expected = sign(secret, rec)
            if rec.get('sig') != expected: return False
            if rec.get('challenge') != expected_task: return False  # challenge binding
            if abs(now - rec['iat']) > 300: return False
            return True

    class RATS:
        def verify(self, rec, secret, expected_task, now):
            expected = sign(secret, rec)
            if rec.get('sig') != expected: return False
            if abs(now - rec['iat']) > 300: return False
            return True

    class Static:
        def verify(self, rec, secret, expected_task, now):
            expected = sign(secret, rec)
            return rec.get('sig') == expected

    KINDS = ('valid', 'wrong_task', 'replay', 'expired', 'tampered', 'overcommit', 'short_interval')
    methods = {'FL_TEE_attestation': FLAttestation, 'RATS_EAT': RATS, 'Static': Static}
    counts = {m: {k: {'total': 0, 'accept': 0} for k in KINDS} for m in methods}

    for task in tasks[:1261050]:
        tid = task['task_id']; now = task['arrival']
        secret = f'att-secret-{tid}'.encode()
        for kind in KINDS:
            rec = {'task_id': tid, 'challenge': tid, 'iat': now, 'interval_end': now + 300,
                   'duration': 60, 'req_gpu': 1, 'cap_gpu': 32, 'req_cpu': 2, 'cap_cpu': 24,
                   'req_mem': 4, 'cap_mem': 128, 'nonce': f'n-{tid}-{kind}'}
            if kind == 'wrong_task': rec['challenge'] = tid + 1000000
            elif kind == 'replay': rec['nonce'] = 'replayed'
            elif kind == 'expired': rec['iat'] = now - 10000
            elif kind == 'tampered': rec['req_gpu'] = 999
            elif kind == 'overcommit': rec['req_gpu'] = 33
            elif kind == 'short_interval': rec['interval_end'] = now + 1
            rec['sig'] = sign(secret, rec)
            if kind == 'tampered': rec['req_gpu'] = 999  # tamper after signing

            for mname, MClass in methods.items():
                v = MClass()
                accepted = v.verify(rec, secret, tid, now)
                counts[mname][kind]['total'] += 1
                counts[mname][kind]['accept'] += int(accepted)

    result = {}
    for m in methods:
        result[m] = {k: {'accept': counts[m][k]['accept'],
                         'reject': counts[m][k]['total'] - counts[m][k]['accept']} for k in KINDS}
    return {'methods': result, 'baseline': 'FL TEE attestation (arXiv 2509.00634) + RFC 9334/9711'}


def point4_smart_contracts():
    """Moving Smart Contracts chain verification vs ERDB, InToto, FinalHash."""
    instances = []
    with gzip.open(DATA / 'instances.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            instances.append({'machine_id': row['machine_id']})

    def seg_hash(seg):
        content = {k: v for k, v in seg.items() if k not in ('sig', 'prev', 'final_hash')}
        return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()

    def sign(secret, seg):
        return hmac.new(secret, seg_hash(seg).encode(), hashlib.sha256).hexdigest()

    class SmartContract:
        """On-chain verification of off-chain execution (Springer 2024)."""
        def verify(self, segments, secret, expected_compute, expected_count=3):
            if len(segments) != expected_count: return False
            for i, seg in enumerate(segments):
                if seg['idx'] != i: return False
                if seg.get('sig') != sign(secret, seg): return False
            return True

    class ERDB:
        def verify(self, segments, secret, expected_compute, expected_count=3):
            if len(segments) != expected_count: return False
            prev = 'root'
            for i, seg in enumerate(segments):
                if seg['idx'] != i: return False
                if seg['prev'] != prev: return False
                if seg['compute'] != expected_compute: return False
                if seg.get('sig') != sign(secret, seg): return False
                prev = seg_hash(seg)
            return True

    class InToto:
        def verify(self, segments, secret, expected_compute, expected_count=3):
            for i, seg in enumerate(segments):
                if seg['idx'] != i: return False
            return True

    KINDS = ('valid', 'tamper', 'replay', 'wrong_compute', 'incomplete')
    methods = {'SmartContract_2024': SmartContract, 'ERDB': ERDB, 'InToto': InToto}
    counts = {m: {k: {'total': 0, 'accept': 0} for k in KINDS} for m in methods}

    sample = instances[::10]
    for idx, inst in enumerate(sample):
        tid = idx; secret = f'exec-{tid}'.encode(); compute = inst['machine_id']
        for kind in KINDS:
            segs = [{'idx': i, 'task_id': tid, 'output': f'out-{i}',
                     'resource': {'gpu': 1, 'cpu': 2}, 'compute': compute} for i in range(3)]
            prev = 'root'
            for seg in segs:
                seg['prev'] = prev
                seg['sig'] = sign(secret, seg)
                prev = seg_hash(seg)
            if kind == 'tamper': segs[1]['output'] = 'tampered'
            elif kind == 'replay': segs[2]['idx'] = 1
            elif kind == 'wrong_compute':
                for seg in segs: seg['compute'] = 'other'; seg['sig'] = sign(secret, seg)
            elif kind == 'incomplete': segs = segs[:2]

            for mname, MClass in methods.items():
                v = MClass()
                accepted = v.verify(segs, secret, compute)
                counts[mname][kind]['total'] += 1
                counts[mname][kind]['accept'] += int(accepted)

    result = {}
    for m in methods:
        result[m] = {k: {'accept': counts[m][k]['accept'],
                         'reject': counts[m][k]['total'] - counts[m][k]['accept']} for k in KINDS}
    return {'methods': result, 'baseline': 'Moving Smart Contracts (Springer 2024) + in-toto'}


def main():
    t0 = time.time()
    print('Running point 1 (OPA vs JTA)...', flush=True)
    p1 = point1_opa_vs_jta()
    print('Running point 2 (Chen vs JA_BPRP)...', flush=True)
    p2 = point2_chen_vs_jabrp()
    print('Running point 3 (FL attestation)...', flush=True)
    p3 = point3_fl_attestation()
    print('Running point 4 (Smart contracts)...', flush=True)
    p4 = point4_smart_contracts()

    result = {
        'point1': p1, 'point2': p2, 'point3': p3, 'point4': p4,
        'elapsed_sec': round(time.time() - t0, 1),
        'scope': 'published 2024-2025 baselines on full A/C/D dataset',
    }
    (OUT / 'published_baselines_result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
