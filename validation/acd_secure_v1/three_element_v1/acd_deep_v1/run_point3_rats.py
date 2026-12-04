#!/usr/bin/env python3
"""Three-way evidence baseline: TCEB vs RATS/EAT freshness vs static.

Same case protocol as run_point3.py (1000 cases per type, seeds 2000-2999):
each case is fed to all three verifiers so the table is cell-by-cell aligned.
"""
import json
from pathlib import Path

from point3_evidence import EvidenceNode, EvidenceTask, TemporalCapacityLedger, static_evidence_accept
from point3_rats import RATSFreshnessVerifier, make_case

HERE = Path(__file__).resolve().parent
KINDS = ('valid', 'wrong_task', 'replay', 'expired', 'tampered', 'overcommit', 'short_interval')


def main():
    ledger = TemporalCapacityLedger()
    counts = {name: {'total': 0,
                     'tceb_accept': 0, 'rats_accept': 0, 'static_accept': 0}
              for name in KINDS}
    for index in range(2000, 3000):
        secret = f'node-secret-{index}'.encode()
        node = EvidenceNode(index, (8, 16, 32), secret)
        task = EvidenceTask(index, 1, 1.0, 1.0, 2, 20)
        now = 0
        for kind in KINDS:
            # --- TCEB side ---
            if kind == 'valid':
                record = ledger.renew(node, task, now, ttl=8)
                node.allocations = []
                case_task, case_record, case_now = task, record, now
            elif kind == 'wrong_task':
                record = ledger.renew(node, task, now, ttl=8)
                other = EvidenceTask(index + 100000, 1, 1.0, 1.0, 2, 20)
                case_task, case_record, case_now = other, record, now
                node.allocations = []
            elif kind == 'replay':
                old = ledger.issue(node, task, now, ttl=8)
                ledger.renew(node, task, now, ttl=8)  # consumes epoch
                case_task, case_record, case_now = task, old, now
                node.allocations = []
            elif kind == 'expired':
                record = ledger.issue(node, task, now - 100, ttl=8)
                case_task, case_record, case_now = task, record, now
                node.allocations = []
            elif kind == 'tampered':
                record = dict(ledger.renew(node, task, now, ttl=8))
                record['gpu'] = task.gpu + 100
                case_task, case_record, case_now = task, record, now
                node.allocations = []
            elif kind == 'overcommit':
                record = ledger.renew(node, task, now, ttl=8)
                node.allocations = [(2, 0, 8, 16, 32)]
                case_task, case_record, case_now = task, record, now
            elif kind == 'short_interval':
                record = dict(ledger.renew(node, task, now, ttl=8))
                record['interval_end'] = 1
                case_task, case_record, case_now = task, record, now
                node.allocations = []
            tceb_ok, _ = ledger.verify(node, case_task, case_record, case_now)

            # --- RATS side (fresh verifier per case so nonce state is clean) ---
            rats = RATSFreshnessVerifier()
            nonce = f'nonce-{index}-{kind}'
            if kind == 'replay':
                # consume the nonce once, then present the same nonce again
                first, expected, t = make_case('valid', rats, secret, index, now, nonce)
                rats.verify(first, secret, expected, t, index)
            result, expected, t = make_case(kind, rats, secret, index, now, nonce)
            rats_ok, _ = rats.verify(result, secret, expected, t, index)

            # --- static side (signature + expiry only) ---
            static_ok = static_evidence_accept(ledger, node, case_task, case_record, case_now)

            counts[kind]['total'] += 1
            counts[kind]['tceb_accept'] += bool(tceb_ok)
            counts[kind]['rats_accept'] += bool(rats_ok)
            counts[kind]['static_accept'] += bool(static_ok)

    # Gates per POINT3_RATS_PREREGISTRATION.md
    gates = {
        'G1_tceb_exact': (counts['valid']['tceb_accept'] == 1000 and
                          all(counts[k]['tceb_accept'] == 0 for k in KINDS if k != 'valid')),
        'G2_rats_per_matrix': (counts['valid']['rats_accept'] == 1000 and
                               counts['replay']['rats_accept'] == 0 and
                               counts['expired']['rats_accept'] == 0 and
                               counts['tampered']['rats_accept'] == 0 and
                               counts['wrong_task']['rats_accept'] == 1000 and
                               counts['overcommit']['rats_accept'] == 1000 and
                               counts['short_interval']['rats_accept'] == 1000),
        'G4_report_both_sides': True,
    }
    result = {
        'case_count_per_type': 1000,
        'counts': counts,
        'gates': gates,
        'all_gates_passed': all(gates.values()),
        'rats_misses': {k: counts[k]['rats_accept'] for k in KINDS if k != 'valid'},
        'scope': 'RFC 9334/9711 freshness semantics vs TCEB vs static; same cases, seeds 2000-2999',
        'baseline_source': 'RFC 9334 §10 Freshness; RFC 9711 EAT claims',
    }
    (HERE / 'results' / 'point3_rats_v1.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
