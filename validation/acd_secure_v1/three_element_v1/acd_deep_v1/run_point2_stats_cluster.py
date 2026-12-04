#!/usr/bin/env python3
"""Cluster-level (day) resampling for the point-2 privacy and enforcement claims.

Replaces the row-level bootstrap + Wilcoxon-over-replicates procedure, which
treated dependent bootstrap copies as independent paired samples
(pseudoreplication). The resampling unit here is the DAY: the A/C/D placements
span 71 distinct day buckets (74.7 days), and rows within a day share the
cluster's scheduling state, so days are the independent unit.

For each replicate we draw n_days day buckets with replacement, pool their rows,
and recompute the statistic on the pooled workload. Policies are held fixed (they
are mechanisms); only the workload is resampled. Percentile intervals are
reported, and no significance test is run over the replicates themselves.

Does not overwrite any existing result file.
"""
import csv
import gzip
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ACD = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'
B = 1000
SEED = 20261201
DAY = 86400.0


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    rows = []
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            rows.append((r['a_id'], r['c_id'], r['d_id'],
                         r['authorized'] == '1',
                         int(float(r['start_time']) // DAY)))
    R = set()
    with gzip.open(ACD / 'acd_authorization.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            R.add((r['a_id'], r['c_id'], r['d_id']))
    auth = [r for r in rows if r[3]]
    N = len(auth)
    nad = Counter((a, d) for a, c, d, _, _ in auth)
    S = defaultdict(set)
    for a, c, d in R:
        S[(a, d)].add(c)
    by_a = defaultdict(list)
    for (a, d) in nad:
        by_a[a].append(d)
    common = {a: sorted(set.intersection(*[S[(a, d)] for d in by_a[a]]))
              for a in by_a}

    # ---- triple universe and per-day mass vectors for each policy ----
    pol = {
        'JA_BPRP': {(a, d): {c: 1.0 / len(common[a]) for c in common[a]}
                    for (a, d) in nad},
        'URFS': {(a, d): {c: 1.0 / len(S[(a, d)]) for c in S[(a, d)]}
                 for (a, d) in nad},
    }
    triples = sorted({(a, c, d) for (a, d) in nad for c in
                      set(pol['JA_BPRP'][a, d]) | set(pol['URFS'][a, d])})
    ti = {t: i for i, t in enumerate(triples)}
    obs = sorted({(a, c) for a, c, d in triples})
    sec = sorted({d for a, c, d in triples})
    omap = {o: i for i, o in enumerate(obs)}
    smap = {d: i for i, d in enumerate(sec)}
    oi = np.array([omap[(a, c)] for a, c, d in triples])
    di = np.array([smap[d] for a, c, d in triples])
    days = sorted({k for _, _, _, _, k in rows})
    dpos = {k: i for i, k in enumerate(days)}
    nd = len(days)

    perday = {}
    for name, p in pol.items():
        M = np.zeros((nd, len(triples)))
        for a, c, d, _, k in auth:
            base = 1.0 / N
            for cc, pc in p[(a, d)].items():
                M[dpos[k], ti[(a, cc, d)]] += base * pc
        perday[name] = M

    def mi(j):
        tot = j.sum()
        if tot <= 0:
            return float('nan')
        p = j / tot
        po = np.bincount(oi, weights=j, minlength=len(obs)) / tot
        pd = np.bincount(di, weights=j, minlength=len(sec)) / tot
        den = po[oi] * pd[di]
        m = p > 0
        return float(np.sum(p[m] * np.log2(p[m] / den[m])))

    point = {name: mi(M.sum(axis=0)) for name, M in perday.items()}

    # ---- cluster bootstrap over days ----
    diffs = np.empty(B)
    vals = {name: np.empty(B) for name in pol}
    for b in range(B):
        idx = rng.integers(0, nd, nd)
        for name, M in perday.items():
            v = mi(M[idx].sum(axis=0))
            vals[name][b] = v
        diffs[b] = vals['JA_BPRP'][b] - vals['URFS'][b]

    def ci(x):
        return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]

    # ---- enforcement: per-row detection advantage, same day clusters ----
    AC = {(a, c) for a, c, d in R}
    AD = {(a, d) for a, c, d in R}
    CD = {(c, d) for a, c, d in R}
    alpha = {(a, c, d) for a in {x[0] for x in R}
             for c in {x[1] for x in R} for d in {x[2] for x in R}
             if (a, c) in AC and (a, d) in AD and (c, d) in CD}
    adv_day = np.zeros(nd)
    cnt_day = np.zeros(nd)
    for a, c, d, au, k in rows:
        i = dpos.get(k)
        if i is None:
            continue
        jta = 0 if au else 1
        pair = 0 if (au or (a, c, d) in alpha) else 1
        adv_day[i] += jta - pair
        cnt_day[i] += 1
    assert len(alpha) == 164820, f'alpha(R) size {len(alpha)} != 164820'
    point_adv = float(adv_day.sum() / cnt_day.sum())
    badv = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, nd, nd)
        badv[b] = adv_day[idx].sum() / cnt_day[idx].sum()

    out = {
        'scope': 'day-cluster resampling (unit = day), replaces row-level '
                 'bootstrap + Wilcoxon over replicates',
        'resampling_unit': 'day bucket of start_time // 86400',
        'n_day_clusters': nd,
        'span_days': max(days) - min(days) + 1,
        'replicates': B,
        'seed': SEED,
        'interval': 'percentile 2.5/97.5',
        'note': 'no significance test is run over bootstrap replicates; '
                'they are not independent samples',
        'privacy_cmi_bits': {
            'point_estimates': point,
            'difference_JA_BPRP_minus_URFS': {
                'point': point['JA_BPRP'] - point['URFS'],
                'bootstrap_mean': float(diffs.mean()),
                'ci95': ci(diffs),
                'fraction_replicates_negative': float((diffs < 0).mean()),
            },
            'per_policy_ci95': {k: ci(v) for k, v in vals.items()},
        },
        'enforcement_detection_advantage': {
            'point': point_adv,
            'bootstrap_mean': float(badv.mean()),
            'ci95': ci(badv),
            'fraction_replicates_positive': float((badv > 0).mean()),
            'alpha_R_size': len(alpha),
        },
        'elapsed_sec': round(time.time() - t0, 1),
    }
    (ACD / 'point2_stats_cluster_result.json').write_text(
        json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()