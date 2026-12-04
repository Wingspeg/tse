#!/usr/bin/env python3
"""Randomized TCEB validity and negative-control evaluation."""
import json
import random
from pathlib import Path

from point3_evidence import EvidenceNode, EvidenceTask, TemporalCapacityLedger, static_evidence_accept

HERE = Path(__file__).resolve().parent


def main():
    rng = random.Random(20261124)
    ledger = TemporalCapacityLedger()
    counts = {name: {'total': 0, 'tceb_reject': 0, 'static_accept': 0}
              for name in ('valid', 'wrong_task', 'replay', 'expired', 'tampered', 'overcommit', 'short_interval')}
    for index in range(1000):
        node = EvidenceNode(index, (8, 16, 32), f'node-secret-{index}'.encode())
        task = EvidenceTask(index + 1, rng.choice((1, 2)), float(rng.choice((1, 2))),
                            float(rng.choice((1, 2))), rng.choice((1, 2, 3)), 20)
        record = ledger.issue(node, task, 0)
        cases = {'valid': (task, record, 0)}
        other = EvidenceTask(task.task_id + 100000, task.gpu, task.cpu, task.memory, task.duration, 20)
        cases['wrong_task'] = (other, record, 0)
        fresh = ledger.renew(node, task, 0)
        cases['valid'] = (task, fresh, 0)
        cases['wrong_task'] = (other, fresh, 0)
        cases['replay'] = (task, record, 0)
        cases['expired'] = (task, fresh, 9)
        bad = dict(fresh); bad['gpu'] = task.gpu + 100
        cases['tampered'] = (task, bad, 0)
        cases['overcommit'] = (task, fresh, 0)
        short = dict(fresh); short['interval_end'] = task.duration - 1
        cases['short_interval'] = (task, short, 0)
        for name, (case_task, case_record, now) in cases.items():
            node.allocations = ([] if name != 'overcommit' else
                                [(task.duration, 0, 8, 16, 32)])
            counts[name]['total'] += 1
            accepted, _ = ledger.verify(node, case_task, case_record, now)
            if not accepted:
                counts[name]['tceb_reject'] += 1
            if static_evidence_accept(ledger, node, case_task, case_record, now):
                counts[name]['static_accept'] += 1
    result = {
        'case_count': 1000, 'counts': counts,
        'valid_accept_all': counts['valid']['tceb_reject'] == 0,
        'invalid_reject_all': all(counts[name]['tceb_reject'] == 1000 for name in counts if name != 'valid'),
        'next_step': 'Bind TCEB verification to P1Engine candidate generation and renewal paths',
        'scope': 'randomized evidence ledger negative controls; not a novelty proof',
    }
    outdir = HERE / 'results'
    outdir.mkdir(exist_ok=True)
    (outdir / 'point3_summary_v4.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
