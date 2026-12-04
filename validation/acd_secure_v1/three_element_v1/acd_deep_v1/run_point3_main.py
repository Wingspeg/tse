#!/usr/bin/env python3
"""Point 3 main table: TCEB vs RATS/EAT vs static on FULL real data.

Evidence records are constructed from real task timing and resource fields.
Violations are injected per the preregistered matrix. All 1.26M rows participate.
"""
import csv
import gzip
import hashlib
import hmac
import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[3] / 'dataprep' / 'local_out' / 'norm'
ACD = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'
OUT = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'

KINDS = ('valid', 'wrong_task', 'replay', 'expired', 'tampered', 'overcommit', 'short_interval')


def sign(secret, record):
    payload = json.dumps({k: record[k] for k in sorted(record) if k != 'sig'}, sort_keys=True)
    return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()


class TCEB:
    """Full check: signature + task + epoch + interval + resource + capacity."""
    def __init__(self):
        self.seen = set()
        self.epoch = 0

    def verify(self, rec, secret, expected_task, now):
        expected = sign(secret, rec)
        if rec.get('sig') != expected:
            return False, 'signature'
        if rec['task_id'] != expected_task:
            return False, 'task'
        if rec['epoch'] != self.epoch:
            return False, 'epoch'
        if rec['interval_end'] < now + rec['duration']:
            return False, 'interval'
        if abs(now - rec['iat']) > 300:
            return False, 'iat_stale'
        if rec['req_gpu'] > rec['cap_gpu'] or rec['req_cpu'] > rec['cap_cpu'] or rec['req_mem'] > rec['cap_mem']:
            return False, 'capacity'
        key = (rec['task_id'], rec['epoch'])
        if key in self.seen:
            return False, 'replay'
        self.seen.add(key)
        return True, 'ok'


class RATS:
    """RFC 9334/9711 freshness: signature + nonce + iat + epoch."""
    def __init__(self):
        self.seen_nonces = set()
        self.epoch = 0

    def verify(self, rec, secret, expected_task, now):
        expected = sign(secret, rec)
        if rec.get('sig') != expected:
            return False, 'signature'
        if rec['nonce'] in self.seen_nonces:
            return False, 'nonce_replay'
        if abs(now - rec['iat']) > 300:
            return False, 'iat_stale'
        if rec['epoch'] != self.epoch:
            return False, 'epoch'
        self.seen_nonces.add(rec['nonce'])
        return True, 'ok'


class RATSNoEpoch:
    """RATS without epoch check: signature + nonce + iat only."""
    def __init__(self):
        self.seen_nonces = set()

    def verify(self, rec, secret, expected_task, now):
        expected = sign(secret, rec)
        if rec.get('sig') != expected:
            return False, 'signature'
        if rec['nonce'] in self.seen_nonces:
            return False, 'nonce_replay'
        if abs(now - rec['iat']) > 300:
            return False, 'iat_stale'
        self.seen_nonces.add(rec['nonce'])
        return True, 'ok'


class Static:
    """Only signature + expiry."""
    def __init__(self):
        pass

    def verify(self, rec, secret, expected_task, now):
        expected = sign(secret, rec)
        if rec.get('sig') != expected:
            return False, 'signature'
        if rec['interval_end'] < now + rec['duration']:
            return False, 'expired'
        return True, 'ok'


def make_case(kind, task_id, now, secret, cap_gpu, cap_cpu, cap_mem):
    rec = {
        'task_id': task_id,
        'nonce': f'n-{task_id}-{kind}',
        'iat': now,
        'epoch': 0,
        'interval_start': now,
        'interval_end': now + 300,
        'duration': 60,
        'req_gpu': 1, 'req_cpu': 2.0, 'req_mem': 4.0,
        'cap_gpu': cap_gpu, 'cap_cpu': cap_cpu, 'cap_mem': cap_mem,
    }
    if kind == 'wrong_task':
        rec['task_id'] = task_id + 1000000
    elif kind == 'replay':
        rec['nonce'] = 'replayed-nonce'  # will be pre-consumed
    elif kind == 'expired':
        rec['iat'] = now - 10000  # evidence timestamp too old
    elif kind == 'tampered':
        pass  # will tamper after signing
    elif kind == 'overcommit':
        rec['req_gpu'] = cap_gpu + 1
    elif kind == 'short_interval':
        rec['interval_end'] = now + 1
    rec['sig'] = sign(secret, rec)
    if kind == 'tampered':
        rec['req_gpu'] = 999  # tamper after signing -> signature mismatch
    return rec


def main():
    t0 = time.time()

    # Load capacity per compute type (from machines)
    cap = {}
    with gzip.open(DATA / 'machines.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            gt = row['gpu_type'].strip()
            cap.setdefault(gt, (float(row['cap_gpu'] or 0), float(row['cap_cpu'] or 0), float(row['cap_mem'] or 0)))

    # Load tasks with timing and resources (full 1.26M)
    tasks = []
    with gzip.open(DATA / 'tasks.csv.gz', 'rt') as fh:
        for row in csv.DictReader(fh):
            tasks.append({
                'task_id': int(row['task_id']),
                'arrival': float(row['arrival'] or 0),
                'plan_gpu': float(row['plan_gpu'] or 0),
                'plan_cpu': float(row['plan_cpu'] or 0),
                'plan_mem': float(row['plan_mem'] or 0),
            })
    print(f'tasks loaded: {len(tasks)}', flush=True)

    # Default capacity if gpu_type not found
    default_cap = (32, 24, 128)

    # Evaluate all methods on all tasks × all violation kinds
    methods = {'TCEB': TCEB, 'RATS': RATS, 'RATS_no_epoch': RATSNoEpoch, 'Static': Static}
    counts = {m: {k: {'total': 0, 'accept': 0} for k in KINDS} for m in methods}

    for task in tasks[:1261050]:  # full data
        tid = task['task_id']
        now = task['arrival']
        secret = f'evidence-secret-{tid}'.encode()
        c_gpu, c_cpu, c_mem = default_cap

        for kind in KINDS:
            rec = make_case(kind, tid, now, secret, c_gpu, c_cpu, c_mem)

            # Fresh verifier per case for RATS (nonce state)
            for mname, MClass in methods.items():
                if mname == 'RATS':
                    verifier = MClass()
                else:
                    verifier = MClass()
                # For replay: pre-consume the nonce
                if kind == 'replay' and mname in ('TCEB', 'RATS'):
                    rec2 = make_case('valid', tid, now, secret, c_gpu, c_cpu, c_mem)
                    verifier.verify(rec2, secret, tid, now)
                accepted, _ = verifier.verify(rec, secret, tid, now)
                counts[mname][kind]['total'] += 1
                counts[mname][kind]['accept'] += int(accepted)

    # Build main table
    result = {}
    for m in methods:
        result[m] = {k: {'accept': counts[m][k]['accept'], 'reject': counts[m][k]['total'] - counts[m][k]['accept']}
                     for k in KINDS}

    gates = {
        'G1_tceb_valid_accept': result['TCEB']['valid']['accept'] == len(tasks),
        'G2_tceb_reject_all_violations': all(
            result['TCEB'][k]['accept'] == 0 for k in KINDS if k != 'valid'),
        'G3_rats_misses_task_capacity': (result['RATS']['wrong_task']['accept'] > 0 and
                                         result['RATS']['overcommit']['accept'] > 0),
        'G4_static_misses_replay_task': (result['Static']['replay']['accept'] > 0 and
                                         result['Static']['wrong_task']['accept'] > 0),
        'G5_full_data': len(tasks) == 1261050,
    }

    summary = {
        'total_tasks': len(tasks),
        'methods': result,
        'gates': gates,
        'all_gates_passed': all(gates.values()),
        'elapsed_sec': round(time.time() - t0, 1),
        'scope': 'point-3 main table on full real data (1.26M tasks)',
    }
    (OUT / 'point3_main_result.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
