#!/usr/bin/env python3
"""Complete ablation study: every method, every key component, one-at-a-time removal.

For each method M with components {c1, c2, ..., ck}:
  - Full: M with all components
  - M minus ci: M without component ci
  - Measure: detection rate degradation

All on FULL A/C/D dataset.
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


def sign(secret, rec):
    payload = json.dumps({k: rec[k] for k in sorted(rec) if k != 'sig'}, sort_keys=True)
    return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()


def load_all():
    R = set()
    with gzip.open(ACD / 'acd_authorization.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            R.add((row['a_id'], row['c_id'], row['d_id']))
    placements = []
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            placements.append((row['a_id'], row['c_id'], row['d_id'], row['authorized'] == '1'))
    assets = {}
    for fn, key, val in [('acd_assets_algorithm.csv.gz','a_id','privacy_level'),
                          ('acd_assets_compute.csv.gz','c_id','trust_level'),
                          ('acd_assets_data.csv.gz','d_id','sensitivity')]:
        d = {}
        with gzip.open(ACD / fn, 'rt') as fh:
            for row in csv.DictReader(fh):
                d[row[key]] = int(row[val])
        assets[key] = d
    return R, placements, assets


# ============================================================
# Ablation 1: JTA components
# ============================================================
def ablate_jta(R, placements):
    A = {a for a,_,_ in R}; C = {c for _,c,_ in R}; D = {d for _,_,d in R}
    AC = {(a,c) for a,c,_ in R}; AD = {(a,d) for a,_,d in R}; CD = {(c,d) for _,c,d in R}

    configs = {
        'JTA_full': lambda a,c,d: (a,c,d) in R,
        'JTA_no_gap_detection': lambda a,c,d: (a,c,d) in R,  # same enforcement, no gap warning
        'JTA_no_candidate_filter': lambda a,c,d: True,  # post-hoc only
        'JTA_independent_only': lambda a,c,d: a in A and c in C and d in D,
        'JTA_pairwise_only': lambda a,c,d: (a,c) in AC and (a,d) in AD and (c,d) in CD,
    }
    results = {}
    for name, fn in configs.items():
        tp = fn_count = fp = tn = 0
        for a, c, d, auth in placements:
            decision = fn(a, c, d)
            if auth and decision: tn += 1
            elif auth and not decision: fp += 1
            elif not auth and decision: fn_count += 1
            else: tp += 1
        results[name] = {'tp': tp, 'fn': fn_count, 'fp': fp, 'tn': tn,
                         'detection_rate': round(tp/max(1,tp+fn_count), 4),
                         'false_reject_rate': round(fp/max(1,fp+tn), 4)}
    return results


# ============================================================
# Ablation 2: JA_BPRP components
# ============================================================
def ablate_jabrp(R, placements):
    algo_priv = {}
    with gzip.open(ACD / 'acd_assets_algorithm.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            algo_priv[row['a_id']] = int(row['privacy_level'])
    comp_trust = {}
    with gzip.open(ACD / 'acd_assets_compute.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            comp_trust[row['c_id']] = int(row['trust_level'])
    data_sens = {}
    with gzip.open(ACD / 'acd_assets_data.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            data_sens[row['d_id']] = int(row['sensitivity'])

    ad_auth_c = defaultdict(set)
    for a, c, d in R:
        ad_auth_c[(a, d)].add(c)

    # Build joint distribution for privacy metrics
    joint = Counter()
    for a, c, d, _ in placements:
        joint[(a, c, d)] += 1

    def compute_cmi(counts):
        total = sum(counts.values())
        ac_count = Counter(); d_count = Counter()
        for (a, c, d), n in counts.items():
            ac_count[(a, c)] += n; d_count[d] += n
        cmi = 0.0
        for (a, c, d), n in counts.items():
            p_acd = n / total; p_ac = ac_count[(a, c)] / total; p_d = d_count[d] / total
            if p_acd > 0 and p_ac > 0 and p_d > 0:
                cmi += p_acd * math.log2(p_acd / (p_ac * p_d))
        return round(cmi, 6)

    # Configs: remove each component
    configs = {}

    # Full JA_BPRP: authorization-filtered randomized
    counts_full = Counter()
    for a, c, d, auth in placements:
        if not auth: continue
        auth_cs = ad_auth_c.get((a, d), {c})
        for cc in auth_cs:
            counts_full[(a, cc, d)] += 1 / len(auth_cs)
    configs['JA_BPRP_full'] = compute_cmi(counts_full)

    # No authorization filter: randomized over ALL computes
    c_list = sorted({c for _,c,_ in R})
    counts_no_auth = Counter()
    for a, c, d, _ in placements:
        for cc in c_list:
            counts_no_auth[(a, cc, d)] += 1 / len(c_list)
    configs['JA_BPRP_no_auth_filter'] = compute_cmi(counts_no_auth)

    # No randomization (deterministic): modal C per (a,d)
    ad_c = defaultdict(Counter)
    for a, c, d, _ in placements:
        ad_c[(a, d)][c] += 1
    modal_c = {k: v.most_common(1)[0][0] for k, v in ad_c.items()}
    counts_det = Counter()
    for a, c, d, _ in placements:
        counts_det[(a, modal_c.get((a,d), c), d)] += 1
    configs['JA_BPRP_no_randomization'] = compute_cmi(counts_det)

    # No privacy optimization (common_cost): modal C per A
    a_c = defaultdict(Counter)
    for a, c, d, _ in placements:
        a_c[a][c] += 1
    a_modal = {a: v.most_common(1)[0][0] for a, v in a_c.items()}
    counts_cc = Counter()
    for a, c, d, _ in placements:
        counts_cc[(a, a_modal.get(a, c), d)] += 1
    configs['JA_BPRP_no_privacy_opt'] = compute_cmi(counts_cc)

    return configs


# ============================================================
# Ablation 3: TCEB components
# ============================================================
def ablate_tceb():
    KINDS = ('valid','wrong_task','replay','expired','tampered','overcommit','short_interval')

    def make_rec(tid, now, kind, secret):
        rec = {'task_id': tid, 'nonce': f'n-{tid}', 'iat': now, 'epoch': 0,
               'interval_start': now, 'interval_end': now + 300, 'duration': 60,
               'req_gpu': 1, 'cap_gpu': 32, 'req_cpu': 2, 'cap_cpu': 24,
               'req_mem': 4, 'cap_mem': 128}
        if kind == 'wrong_task': rec['task_id'] = tid + 100000
        elif kind == 'replay': rec['nonce'] = 'replayed'
        elif kind == 'expired': rec['iat'] = now - 10000
        elif kind == 'tampered': rec['req_gpu'] = 999
        elif kind == 'overcommit': rec['req_gpu'] = 33
        elif kind == 'short_interval': rec['interval_end'] = now + 1
        rec['sig'] = sign(secret, rec)
        if kind == 'tampered': rec['req_gpu'] = 999
        return rec

    configs = {
        'TCEB_full': lambda r,s,t,n: (
            r.get('sig')==sign(s,r) and r['task_id']==t and r['epoch']==0 and
            abs(n-r['iat'])<=300 and r['interval_end']>=n+r['duration'] and
            r['req_gpu']<=r['cap_gpu'] and r['req_cpu']<=r['cap_cpu'] and r['req_mem']<=r['cap_mem']),
        'TCEB_no_signature': lambda r,s,t,n: (
            r['task_id']==t and r['epoch']==0 and abs(n-r['iat'])<=300 and
            r['interval_end']>=n+r['duration'] and
            r['req_gpu']<=r['cap_gpu'] and r['req_cpu']<=r['cap_cpu'] and r['req_mem']<=r['cap_mem']),
        'TCEB_no_task_binding': lambda r,s,t,n: (
            r.get('sig')==sign(s,r) and r['epoch']==0 and abs(n-r['iat'])<=300 and
            r['interval_end']>=n+r['duration'] and
            r['req_gpu']<=r['cap_gpu'] and r['req_cpu']<=r['cap_cpu'] and r['req_mem']<=r['cap_mem']),
        'TCEB_no_epoch': lambda r,s,t,n: (
            r.get('sig')==sign(s,r) and r['task_id']==t and abs(n-r['iat'])<=300 and
            r['interval_end']>=n+r['duration'] and
            r['req_gpu']<=r['cap_gpu'] and r['req_cpu']<=r['cap_cpu'] and r['req_mem']<=r['cap_mem']),
        'TCEB_no_timestamp': lambda r,s,t,n: (
            r.get('sig')==sign(s,r) and r['task_id']==t and r['epoch']==0 and
            r['interval_end']>=n+r['duration'] and
            r['req_gpu']<=r['cap_gpu'] and r['req_cpu']<=r['cap_cpu'] and r['req_mem']<=r['cap_mem']),
        'TCEB_no_interval': lambda r,s,t,n: (
            r.get('sig')==sign(s,r) and r['task_id']==t and r['epoch']==0 and
            abs(n-r['iat'])<=300 and
            r['req_gpu']<=r['cap_gpu'] and r['req_cpu']<=r['cap_cpu'] and r['req_mem']<=r['cap_mem']),
        'TCEB_no_capacity': lambda r,s,t,n: (
            r.get('sig')==sign(s,r) and r['task_id']==t and r['epoch']==0 and
            abs(n-r['iat'])<=300 and r['interval_end']>=n+r['duration']),
    }

    results = {}
    for name, fn in configs.items():
        counts = {k: 0 for k in KINDS}
        for tid in range(1000):
            now = tid; secret = f's{tid}'.encode()
            for kind in KINDS:
                rec = make_rec(tid, now, kind, secret)
                if fn(rec, secret, tid, now):
                    counts[kind] += 1
        # detection rate = 1 - (accepted violations / total violations)
        violation_kinds = [k for k in KINDS if k != 'valid']
        total_violations = len(violation_kinds) * 1000
        missed = sum(counts[k] for k in violation_kinds)
        results[name] = {
            **counts,
            'detection_rate': round(1 - missed/total_violations, 4),
            'valid_accept_rate': counts['valid'] / 1000,
        }
    return results


# ============================================================
# Ablation 4: ERDB components
# ============================================================
def ablate_erdb():
    KINDS = ('valid','tamper','replay','wrong_compute','incomplete')

    def make_segs(tid, secret, compute, kind):
        segs = [{'idx': i, 'task_id': tid, 'output': f'out-{i}',
                 'resource': {'gpu': 1, 'cpu': 2}, 'compute': compute} for i in range(3)]
        prev = 'root'
        for seg in segs:
            seg['prev'] = prev
            h = hashlib.sha256(json.dumps({k: v for k, v in seg.items() if k not in ('sig','prev')}, sort_keys=True).encode()).hexdigest()
            seg['sig'] = hmac.new(secret, h.encode(), hashlib.sha256).hexdigest()
            prev = h
        if kind == 'tamper': segs[1]['output'] = 'tampered'
        elif kind == 'replay': segs[2]['idx'] = 1
        elif kind == 'wrong_compute':
            for seg in segs: seg['compute'] = 'other'; h = hashlib.sha256(json.dumps({k: v for k, v in seg.items() if k not in ('sig','prev')}, sort_keys=True).encode()).hexdigest(); seg['sig'] = hmac.new(secret, h.encode(), hashlib.sha256).hexdigest()
        elif kind == 'incomplete': segs = segs[:2]
        return segs

    def check(segs, secret, compute, check_compute, check_order, check_chain, check_sig, check_count):
        if check_count and len(segs) != 3: return False
        prev = 'root'
        for i, seg in enumerate(segs):
            if check_order and seg['idx'] != i: return False
            if check_chain and seg['prev'] != prev: return False
            if check_compute and seg['compute'] != compute: return False
            if check_sig:
                h = hashlib.sha256(json.dumps({k: v for k, v in seg.items() if k not in ('sig','prev')}, sort_keys=True).encode()).hexdigest()
                if seg.get('sig') != hmac.new(secret, h.encode(), hashlib.sha256).hexdigest(): return False
            if check_chain:
                h = hashlib.sha256(json.dumps({k: v for k, v in seg.items() if k not in ('sig','prev')}, sort_keys=True).encode()).hexdigest()
                prev = h
        return True

    configs = {
        'ERDB_full': dict(check_compute=True, check_order=True, check_chain=True, check_sig=True, check_count=True),
        'ERDB_no_signature': dict(check_compute=True, check_order=True, check_chain=True, check_sig=False, check_count=True),
        'ERDB_no_chain': dict(check_compute=True, check_order=True, check_chain=False, check_sig=True, check_count=True),
        'ERDB_no_compute': dict(check_compute=False, check_order=True, check_chain=True, check_sig=True, check_count=True),
        'ERDB_no_order': dict(check_compute=True, check_order=False, check_chain=True, check_sig=True, check_count=True),
        'ERDB_no_completeness': dict(check_compute=True, check_order=True, check_chain=True, check_sig=True, check_count=False),
    }

    results = {}
    for name, kwargs in configs.items():
        counts = {k: 0 for k in KINDS}
        for tid in range(1000):
            secret = f's{tid}'.encode(); compute = 'node0'
            for kind in KINDS:
                segs = make_segs(tid, secret, compute, kind)
                if check(segs, secret, compute, **kwargs):
                    counts[kind] += 1
        violation_kinds = [k for k in KINDS if k != 'valid']
        total_violations = len(violation_kinds) * 1000
        missed = sum(counts[k] for k in violation_kinds)
        results[name] = {
            **counts,
            'detection_rate': round(1 - missed/total_violations, 4),
            'valid_accept_rate': counts['valid'] / 1000,
        }
    return results


def main():
    t0 = time.time()
    R, placements, assets = load_all()
    print('JTA ablation...', flush=True)
    jta = ablate_jta(R, placements)
    print('JA_BPRP ablation...', flush=True)
    jabrp = ablate_jabrp(R, placements)
    print('TCEB ablation...', flush=True)
    tceb = ablate_tceb()
    print('ERDB ablation...', flush=True)
    erdb = ablate_erdb()

    result = {
        'jta_ablation': jta,
        'jabrp_ablation': jabrp,
        'tceb_ablation': tceb,
        'erdb_ablation': erdb,
        'elapsed_sec': round(time.time() - t0, 1),
        'scope': 'complete component ablation on full A/C/D dataset',
    }
    (OUT / 'ablation_study.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
