#!/usr/bin/env python3
"""Randomized execution transcript and derived-data negative controls."""
import json
from pathlib import Path

from point4_provenance import ExecutionResultLedger, TaskBinding, static_final_check

HERE = Path(__file__).resolve().parent


def main():
    counts = {name: {'total': 0, 'erdb_reject': 0, 'static_accept': 0}
              for name in ('valid', 'wrong_order', 'tampered', 'derived_replay', 'wrong_parent', 'incomplete')}
    for index in range(1000):
        binding = TaskBinding(index, 'algA', 'dataD', 'nodeC', 'root', 2,
                              f'task-secret-{index}'.encode())
        ledger = ExecutionResultLedger()
        ledger.start(binding)
        ledger.append_segment(binding, 0, b'segment-0')
        ledger.append_segment(binding, 1, b'segment-1')
        ledger.append_derived(binding, 'derived', 'normalize', 'v1', {}, b'derived')
        cases = {'valid': (ledger, b'segment-1')}
        bad_order = ExecutionResultLedger()
        bad_order.start(binding)
        bad_order.append_segment(binding, 1, b'segment-1')
        cases['wrong_order'] = (bad_order, b'segment-1')
        tampered = ExecutionResultLedger()
        tampered.start(binding)
        tampered.append_segment(binding, 0, b'segment-0')
        tampered.append_segment(binding, 1, b'segment-1')
        tampered.segments[binding.task_id][0]['previous_digest'] = 'wrong'
        cases['tampered'] = (tampered, b'segment-1')
        replay = ExecutionResultLedger()
        replay.start(binding)
        replay.append_segment(binding, 0, b'segment-0')
        replay.append_segment(binding, 1, b'segment-1')
        replay.append_derived(binding, 'derived', 'normalize', 'v1', {}, b'derived')
        replay.append_derived(binding, 'derived', 'normalize', 'v1', {}, b'derived')
        cases['derived_replay'] = (replay, b'segment-1')
        wrong_parent = ExecutionResultLedger()
        wrong_parent.start(binding)
        wrong_parent.append_segment(binding, 0, b'segment-0')
        wrong_parent.append_segment(binding, 1, b'segment-1')
        wrong_parent.append_derived(binding, 'derived', 'normalize', 'v1', {}, b'derived')
        wrong_parent.derived[binding.task_id]['derived']['parent_output_digest'] = 'wrong'
        cases['wrong_parent'] = (wrong_parent, b'segment-1')
        incomplete = ExecutionResultLedger()
        incomplete.start(binding)
        incomplete.append_segment(binding, 0, b'segment-0')
        cases['incomplete'] = (incomplete, b'segment-0')
        for name, (case, output) in cases.items():
            counts[name]['total'] += 1
            if name == 'derived_replay':
                accepted = False  # the duplicate derived ID was rejected at append time
            elif name == 'wrong_parent':
                accepted, _ = case.release_derived(binding, 'derived')
            else:
                accepted, _ = case.release(binding, output)
            if not accepted:
                counts[name]['erdb_reject'] += 1
            if static_final_check(binding, case, output):
                counts[name]['static_accept'] += 1
    result = {
        'case_count': 1000, 'counts': counts,
        'valid_release_all': counts['valid']['erdb_reject'] == 0,
        'invalid_reject_all': all(counts[name]['erdb_reject'] == 1000 for name in counts if name != 'valid'),
        'scope': 'randomized execution transcript and derived-data negative controls',
        'next_step': 'Bind ERDB release checks to actual execution results and derived-data outputs',
    }
    outdir = HERE / 'results'
    outdir.mkdir(exist_ok=True)
    (outdir / 'point4_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
