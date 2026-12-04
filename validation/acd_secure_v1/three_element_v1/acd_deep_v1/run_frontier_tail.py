#!/usr/bin/env python3
"""Reviewer M7 (tail of the cost model): report what winsorizing at 20 hides.

Reuses dataprep/04_frontier.py verbatim (load / cell_table / build_problem /
blahut / capacity) so the population, filters and budgets are identical to the
frontier already in the paper.  Nothing in the frontier is recomputed or
overwritten; this writes a NEW file.

Reports, per channel X in {algo, tenant, datagroup} at min_cell=500:
  * the raw (un-winsorized) cross-cell duration-ratio distribution: percentiles
    p50/p90/p99/max, unweighted and placement-weighted, plus the count and mass
    of cells above the cap;
  * the same for the card-second ratio;
  * the capacity-overflow tail across the 20 beta anchors: percentiles of
    overflow_vs_obs and the per-type concentration of the overflow.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATAPREP = HERE.parents[3] / 'dataprep'
os.environ.setdefault('SEC_OUT', str(DATAPREP / 'local_out'))
sys.path.insert(0, str(DATAPREP))

spec = importlib.util.spec_from_file_location('frontier04', DATAPREP / '04_frontier.py')
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)

OUT = DATAPREP / 'local_out' / 'acd'
PCTS = [50, 90, 99]


def dist_stats(vals, weights=None):
    v = np.asarray(vals, dtype=float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return None
    o = np.argsort(v)
    v = v[o]
    out = {'n': int(v.size), 'min': float(v[0]), 'max': float(v[-1])}
    if weights is None:
        for q in PCTS:
            out[f'p{q}'] = float(np.percentile(v, q))
        out['mean'] = float(v.mean())
    else:
        w = np.asarray(weights, dtype=float)[o]
        w = w / w.sum()
        cdf = np.cumsum(w)
        for q in PCTS:
            out[f'p{q}'] = float(v[np.searchsorted(cdf, q / 100.0)])
        out['mean'] = float((v * w).sum())
    return out


def main():
    t0 = time.time()
    ins, mc = F.load()
    gpu = mc[mc['cap_gpu'] > 0]
    span = float(ins['end'].max() - ins['start'].min())
    cap = gpu.groupby('gpu_type')['cap_gpu'].sum()
    demand = ins.groupby('T_obs')['csec'].sum()
    cap_s = (cap * span).astype(float)
    util = float(demand.sum() / cap_s.sum())
    cap_by_type = {k: float(v) for k, v in cap_s.items()}
    n_all = float(len(ins))

    res = {'winsor_cap': F.WINSOR, 'min_cell': F.MIN_CELL,
           'utilisation_overall': util, 'channels': {}}

    for xcol, nm in (('A', 'algo'), ('U', 'tenant'), ('D', 'datagroup')):
        tab = F.cell_table(ins, xcol, F.MIN_CELL)
        prob = F.build_problem(tab, xcol, cap_by_type, util, n_all)
        ok = prob['ok']
        N = prob['N']
        p = prob['p']
        entry = {'n_symbols': int(len(p)), 'n_types': len(prob['ts']),
                 'placements': float(prob['ntot']), 'ratios': {}}
        for dname in ('D_dur', 'D_csec'):
            D = prob[dname]
            vals = D[ok]
            wts = N[ok]
            above = vals > F.WINSOR
            # mass the cap removes from the expected distortion under the habit
            raw_mass = float((p[:, None] * np.where(ok, D, 0.0)).sum())
            win_mass = float((p[:, None] * np.where(ok, F.winsor(D, F.WINSOR), 0.0)).sum())
            entry['ratios'][dname] = {
                'unweighted': dist_stats(vals),
                'placement_weighted': dist_stats(vals, wts),
                'cells_above_cap': int(above.sum()),
                'cells_total': int(vals.size),
                'share_above_cap': float(above.mean()),
                'placement_share_above_cap': float(wts[above].sum() / wts.sum()),
                'habit_expected_distortion_raw': raw_mass,
                'habit_expected_distortion_winsorized': win_mass,
            }
        # overflow tail across the same 20 anchors, winsorized duration cost
        D = F.winsor(prob['D_dur'], F.WINSOR)
        obs_P = np.zeros_like(D)
        obs_P[np.arange(len(p)), prob['obs']] = 1.0
        _, obs_over = F.capacity(prob, obs_P)
        overs, per_type = [], []
        for beta in F.BETAS:
            P, R, Ed, q, _ = F.blahut(prob, beta, D)
            sec, over = F.capacity(prob, P)
            overs.append(over - obs_over)
            b = prob['budget_csec']
            exc = np.maximum(sec - b, 0.0)
            per_type.append({t: float(exc[j] / max(exc.sum(), 1e-12))
                             for j, t in enumerate(prob['ts'])})
        entry['overflow'] = {
            'observed_habit_overflow': float(obs_over),
            'overflow_vs_obs': dist_stats(overs),
            'n_anchors': len(overs),
            'n_feasible_relative': int(sum(1 for o in overs if o <= 1e-3)),
            'per_type_share_at_worst_anchor': per_type[int(np.argmax(overs))],
        }
        res['channels'][nm] = entry
        print(f"{nm}: dur p99={entry['ratios']['D_dur']['unweighted']['p99']:.3f} "
              f"max={entry['ratios']['D_dur']['unweighted']['max']:.1f} "
              f"above_cap={entry['ratios']['D_dur']['cells_above_cap']}/"
              f"{entry['ratios']['D_dur']['cells_total']}", flush=True)

    res['elapsed_sec'] = round(time.time() - t0, 1)
    res['scope'] = ('reviewer M7 tail: raw ratio percentiles and capacity-overflow '
                    'distribution, same population/filters/budgets as 04_frontier.py')
    (OUT / 'frontier_tail_result.json').write_text(json.dumps(res, indent=2) + '\n')
    print(json.dumps(res, indent=2))


if __name__ == '__main__':
    main()