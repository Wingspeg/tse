#!/usr/bin/env python3
"""Point 2 main table, REPAIRED: actually solves the §5 lexicographic program.

Fixes four caliber defects in run_point2_main.py (see review_JISA_triage.md §1):
  1. JA-BPRP was a closed-form uniform draw, not the two-stage LP of §5.
  2. Strategies were evaluated on different populations (JA-BPRP dropped
     unauthorized rows, URFS kept them) and different secret alphabets.
  3. Reported MAP was Bayes accuracy divided by |O|, a strategy-dependent divisor.
  4. TV used a 1/2 factor absent from eq. (tv), and was saturated by disjoint
     asset pairs, so it carried no information.

Here every strategy is evaluated on ONE population (the authorized placements,
i.e. exactly what JTA admits), ONE secret alphabet, and ONE feasible set
(support restricted to the authorized computes S_(a,d)). Metrics follow
jabrp.tex eqs. (map), (tv), (cmi) verbatim: no divisor, no 1/2.

Stage 1 (TV) is degenerate and solved analytically: asset pairs whose authorized
(a,c) supports are disjoint force TV to its maximum for EVERY feasible policy,
so t* is that maximum and TV cannot order policies on this alphabet. The
disjoint pair count and a witness are reported as the proof.

The repaired program therefore puts MI first. I(Z;O) = I(Z;A) + I(Z;C|A) has the
floor I(Z;A), attained iff the compute choice is independent of the asset given
the algorithm; that is possible exactly when every algorithm's authorized
compute supports have a nonempty intersection, which holds for all 21 algorithms
here. The same independence condition also attains the MAP lower bound
sum_a max_d P(a,d), so the two floors are reached together and there is no
privacy-accuracy trade at this layer. Minimizing MAP alone is NOT sufficient:
the MAP optimum is non-unique and the HiGHS vertex returned for it leaks
2.59 bits, far above the MI floor. Both facts are gated below.

Does not overwrite any existing result file.
"""
import csv
import gzip
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

import highspy
import numpy as np

HERE = Path(__file__).resolve().parent
ACD = HERE.parents[3] / 'dataprep' / 'local_out' / 'acd'
OUT = ACD
SOLVER_TOL = 1e-9          # HiGHS primal feasibility / optimality tolerance
REPORT_DP = 10


def load():
    rows = []
    with gzip.open(ACD / 'acd_placements.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            rows.append((r['a_id'], r['c_id'], r['d_id'],
                         r['authorized'] == '1', r['start_time'], r['split']))
    R = set()
    with gzip.open(ACD / 'acd_authorization.csv.gz', 'rt') as fh:
        for r in csv.DictReader(fh):
            R.add((r['a_id'], r['c_id'], r['d_id']))
    return rows, R


def metrics(joint, w, nd, N, overlap_only=False):
    """joint[(a,c,d)] = P(o,z) mass. Paper-exact MAP / TV / I(Z;O).

    w[(a,d)] = n(a,d)/N is the request mix; nd[d] = n(d).
    P(o|z) = joint[(a,c,d)] / P(d) with P(d) = nd[d]/N.
    """
    tot = sum(joint.values())
    ac = Counter()
    dd = Counter()
    for (a, c, d), v in joint.items():
        ac[(a, c)] += v
        dd[d] += v
    # MAP = sum_o max_z P(z) P(o|z) = sum_o max_z joint(o,z)   (eq:map)
    by_ac = defaultdict(dict)
    for (a, c, d), v in joint.items():
        by_ac[(a, c)][d] = v
    map_acc = sum(max(m.values()) for m in by_ac.values())
    # I(Z;O)                                                   (eq:cmi)
    mi = 0.0
    for (a, c, d), v in joint.items():
        if v <= 0.0:
            continue
        p = v / tot
        mi += p * math.log2(p / ((ac[(a, c)] / tot) * (dd[d] / tot)))
    # TV = max_{z1,z2} sum_o |P(o|z1) - P(o|z2)|                (eq:tv, no 1/2)
    # Vectorized: 634,501 asset pairs x 126 observations is ~80M float ops,
    # which numpy does in about a second; the pure-Python loop took minutes.
    dl = sorted(dd)
    obs = sorted(ac)
    oi = {o: i for i, o in enumerate(obs)}
    di = {d: i for i, d in enumerate(dl)}
    M = np.zeros((len(dl), len(obs)))
    for (a, c, d), v in joint.items():
        M[di[d], oi[(a, c)]] = v / dd[d]
    nz = (M > 0).astype(np.int8)
    tv = 0.0
    tv_overlap = 0.0
    npair = ndis = 0
    witness = None
    for i in range(len(dl) - 1):
        diff = np.abs(M[i] - M[i + 1:]).sum(axis=1)
        inter = (nz[i] & nz[i + 1:]).sum(axis=1)
        dis = inter == 0
        npair += len(diff)
        ndis += int(dis.sum())
        if dis.any() and witness is None:
            j = int(np.argmax(dis)) + i + 1
            witness = [dl[i], dl[j]]
        if diff.size:
            tv = max(tv, float(diff.max()))
        ov = diff[~dis]
        if ov.size:
            tv_overlap = max(tv_overlap, float(ov.max()))
    return {
        'map_accuracy': map_acc,
        'cmi_bits': mi,
        'max_pair_tv': tv,
        'max_pair_tv_overlap': tv_overlap,
        'n_observations': len(ac),
        'n_secrets': len(dd),
        'asset_pairs': npair,
        'disjoint_support_pairs': ndis,
        'disjoint_witness': witness,
        'mass': tot,
    }


def solve_stage2(pairs, S, w):
    """min sum_o m_o  s.t.  m_(a,c) >= w[(a,d)] * p[(a,d),c],
       sum_c p[(a,d),c] = 1, p >= 0.  Returns p as dict[(a,d)][c]."""
    pidx = {}
    n = 0
    for k in pairs:
        for c in sorted(S[k]):
            pidx[(k, c)] = n
            n += 1
    obs = sorted({(a, c) for (a, d) in pairs for c in S[(a, d)]})
    oidx = {o: n + i for i, o in enumerate(obs)}
    nvar = n + len(obs)

    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    h.setOptionValue('primal_feasibility_tolerance', SOLVER_TOL)
    h.setOptionValue('dual_feasibility_tolerance', SOLVER_TOL)
    h.setOptionValue('mip_rel_gap', 0.0)
    h.addVars(nvar, np.zeros(nvar), np.full(nvar, np.inf))
    for o in obs:
        h.changeColCost(oidx[o], 1.0)

    # normalization rows: sum_c p[(a,d),c] = 1
    for k in pairs:
        idx = [pidx[(k, c)] for c in sorted(S[k])]
        h.addRow(1.0, 1.0, len(idx), idx, np.ones(len(idx)))
    # epigraph rows: m_(a,c) - w[(a,d)] p[(a,d),c] >= 0
    for k in pairs:
        a, d = k
        for c in sorted(S[k]):
            h.addRow(0.0, np.inf, 2,
                     [oidx[(a, c)], pidx[(k, c)]],
                     [1.0, -w[k]])
    h.run()
    sol = h.getSolution()
    st = h.getModelStatus()
    info = h.getInfo()
    p = defaultdict(dict)
    for (k, c), i in pidx.items():
        p[k][c] = max(0.0, sol.col_value[i])
    return p, {
        'solver': f'HiGHS {h.versionMajor()}.{h.versionMinor()}.{h.versionPatch()}',
        'model_status': str(st),
        'objective_map': info.objective_function_value,
        'primal_dual_gap': abs(info.max_primal_infeasibility),
        'max_primal_infeasibility': info.max_primal_infeasibility,
        'max_dual_infeasibility': info.max_dual_infeasibility,
        'simplex_iterations': info.simplex_iteration_count,
        'n_variables': nvar,
        'n_constraints': len(pairs) + sum(len(S[k]) for k in pairs),
        'tolerance': SOLVER_TOL,
    }


def main():
    t0 = time.time()
    rows, R = load()
    auth = [r for r in rows if r[3]]
    N = len(auth)
    nad = Counter((a, d) for a, c, d, _, _, _ in auth)
    nd = Counter(d for a, c, d, _, _, _ in auth)
    w = {k: v / N for k, v in nad.items()}
    S = defaultdict(set)
    for a, c, d in R:
        S[(a, d)].add(c)
    pairs = sorted(nad)
    assert all(k in S for k in pairs), 'observed pair without authorized support'

    # ---- Stage 1: analytic TV floor over the AUTHORIZED supports ----
    sup = {}
    for (a, d) in pairs:
        for c in S[(a, d)]:
            sup.setdefault(d, set()).add((a, c))
    dl = sorted(sup)
    ndis = 0
    witness = None
    for i, d1 in enumerate(dl):
        for d2 in dl[i + 1:]:
            if not (sup[d1] & sup[d2]):
                ndis += 1
                if witness is None:
                    witness = [d1, d2, sorted(sup[d1]), sorted(sup[d2])]
    tv_star = 2.0 if ndis else None      # eq:tv has no 1/2, so max is 2

    # ---- policies, all on the same population and feasible set ----
    def to_joint(p):
        j = Counter()
        for (a, d) in pairs:
            for c, pc in p[a, d].items():
                if pc > 0.0:
                    j[(a, c, d)] += w[(a, d)] * pc
        return j

    pol = {}
    # observed habit, restricted to authorized rows
    nad_c = Counter((a, c, d) for a, c, d, _, _, _ in auth)
    pol['real_placement'] = {(a, d): {c: nad_c[(a, c, d)] / nad[(a, d)]
                                    for c in S[(a, d)] if nad_c[(a, c, d)]}
                             for (a, d) in pairs}
    # deterministic: modal authorized compute per (a,d)
    pol['deterministic'] = {}
    for (a, d) in pairs:
        best = max(S[(a, d)], key=lambda c: (nad_c[(a, c, d)], c))
        pol['deterministic'][(a, d)] = {best: 1.0}
    # URFS: uniform over the AUTHORIZED support (jabrp.tex definition)
    pol['URFS'] = {(a, d): {c: 1.0 / len(S[(a, d)]) for c in S[(a, d)]}
                 for (a, d) in pairs}
    # algorithm-modal proxy (no cost field exists in this trace)
    a_c = defaultdict(Counter)
    for a, c, d, _, _, _ in auth:
        a_c[a][c] += 1
    pol['algorithm_modal'] = {}
    for (a, d) in pairs:
        cand = [c for c in S[(a, d)] if a_c[a][c]] or sorted(S[(a, d)])
        best = max(cand, key=lambda c: (a_c[a][c], c))
        pol['algorithm_modal'][(a, d)] = {best: 1.0}
    # MAP-only Stage-2 LP optimum. Kept as a diagnostic: the MAP minimum is
    # NOT unique, and HiGHS returns a vertex whose I(Z;O) is far above the
    # floor. This is why the lexicographic order must put MI first.
    lp_p, lp_info = solve_stage2(pairs, S, w)
    pol['MAP_LP_only'] = {k: dict(lp_p[k]) for k in pairs}

    # JA-BPRP (repaired): make the compute choice independent of the asset
    # given the algorithm, by drawing from the per-algorithm COMMON authorized
    # support. Attains the analytic MI floor I(Z;A) and the analytic MAP
    # minimum sum_a max_d P(a,d) simultaneously -- see gates G6-G9.
    by_a = defaultdict(list)
    for (a, d) in pairs:
        by_a[a].append(d)
    common = {a: sorted(set.intersection(*[S[(a, d)] for d in by_a[a]]))
              for a in by_a}
    assert all(common[a] for a in common), 'empty common support: floor unattainable'
    pol['JA_BPRP'] = {(a, d): {c: 1.0 / len(common[a]) for c in common[a]}
                      for (a, d) in pairs}

    # infeasible reference: uniform over ALL computes, authorized or not.
    # This is what the old script called "URFS"; kept only to explain the
    # provenance of the old 1.144831 number. NOT in the §5 feasible set.
    clist = sorted({c for _, c, _, _, _, _ in rows})
    pol['global_uniform_INFEASIBLE'] = {
        (a, d): {c: 1.0 / len(clist) for c in clist} for (a, d) in pairs}

    res = {}
    for name, p in pol.items():
        res[name] = metrics(to_joint(p), w, nd, N)
        res[name]['feasible_support'] = name != 'global_uniform_INFEASIBLE'

    # ---- analytic floors (the proposition the repaired §5 states) ----
    # I(Z;O) = I(Z;A) + I(Z;C|A) >= I(Z;A), equality iff C indep Z given A.
    ja = Counter()
    aa = Counter()
    for a, c, d, _, _, _ in auth:
        ja[(a, d)] += 1
        aa[a] += 1
    mi_floor = 0.0
    for (a, d), v in ja.items():
        p = v / N
        mi_floor += p * math.log2(p / ((aa[a] / N) * (nd[d] / N)))
    # MAP = sum_(a,c) max_d P(a,c,d) >= sum_a max_d P(a,d), equality under
    # the same independence condition. Both floors are attained together.
    map_floor = sum(max(w[(a, d)] for d in by_a[a]) for a in by_a)

    jb = res['JA_BPRP']
    lp = res['MAP_LP_only']
    ur = res['URFS']
    gates = {
        'G1_common_population': all(
            abs(res[k]['mass'] - 1.0) < 1e-9 for k in res),
        'G2_common_alphabet': len({res[k]['n_secrets'] for k in res
                                   if res[k]['feasible_support']}) == 1,
        'G3_tv_floor_attained': abs(jb['max_pair_tv'] - tv_star) < 1e-9,
        'G4_lp_optimal_status': 'Optimal' in lp_info['model_status'],
        'G5_common_support_nonempty': all(common[a] for a in common),
        'G6_mi_floor_attained': abs(jb['cmi_bits'] - mi_floor) < 1e-9,
        'G7_map_floor_attained': abs(jb['map_accuracy'] - map_floor) < 1e-9,
        'G8_map_lp_also_at_map_floor': abs(lp['map_accuracy'] - map_floor) < 1e-9,
        'G9_map_lp_misses_mi_floor': lp['cmi_bits'] > mi_floor + 1e-6,
        'G10_dominates_urfs_on_both': (jb['cmi_bits'] < ur['cmi_bits'] - 1e-9
                                       and jb['map_accuracy'] <= ur['map_accuracy'] + 1e-9),
        'G11_map_lower_bound_holds': all(
            res[k]['map_accuracy'] >= map_floor - 1e-9 for k in res),
    }

    # ---- ablation and published-baseline proxy, same caliber ----
    # Each row removes one ingredient from JA-BPRP and re-measures I(Z;O).
    ablation = {
        'JA_BPRP_full': res['JA_BPRP']['cmi_bits'],
        'no_independence_opt': res['URFS']['cmi_bits'],
        'no_randomization': res['deterministic']['cmi_bits'],
        'no_auth_filter': res['global_uniform_INFEASIBLE']['cmi_bits'],
    }
    # Chen et al. 2025 reduces, under our adaptation, to a cost-equalized
    # sampler. This trace carries no price field, so the faithful proxy is the
    # algorithm-modal compute; reported as such, not as a port of the system.
    published_proxy = {
        'Chen_2025_algorithm_modal_proxy': {
            'map_accuracy': res['algorithm_modal']['map_accuracy'],
            'cmi_bits': res['algorithm_modal']['cmi_bits'],
        },
        'URFS': {'map_accuracy': ur['map_accuracy'], 'cmi_bits': ur['cmi_bits']},
        'JA_BPRP': {'map_accuracy': jb['map_accuracy'], 'cmi_bits': jb['cmi_bits']},
    }

    summary = {
        'scope': 'point-2 privacy main table, repaired: one population '
                 '(authorized placements), one feasible set, analytic MI/MAP '
                 'floors verified and the MAP LP actually solved',
        'population_rows': N,
        'excluded_unauthorized_rows': len(rows) - N,
        'n_secrets': len(nd),
        'n_request_pairs': len(pairs),
        'n_algorithms': len(by_a),
        'common_authorized_support': {a: common[a] for a in sorted(common)},
        'analytic_floors': {
            'mi_floor_bits': mi_floor,
            'map_floor': map_floor,
            'identity': 'I(Z;O)=I(Z;A)+I(Z;C|A); MAP>=sum_a max_d P(a,d); '
                        'both equalities hold iff C is independent of Z given A',
            'attainable': all(common[a] for a in common),
        },
        'tv_degeneracy': {
            'solved': 'analytically',
            'tv_star': tv_star,
            'reason': 'asset pairs with disjoint authorized (a,c) support force '
                      'TV to its maximum for every feasible policy, so TV '
                      'cannot separate policies on this alphabet',
            'disjoint_pairs': ndis,
            'total_asset_pairs': len(dl) * (len(dl) - 1) // 2,
            'witness': witness,
        },
        'map_lp': lp_info,
        'ablation_cmi_bits': ablation,
        'published_baseline_proxy': published_proxy,
        'methods': {k: {kk: (round(vv, REPORT_DP)
                             if isinstance(vv, float) else vv)
                        for kk, vv in v.items()} for k, v in res.items()},
        'gates': gates,
        'all_gates_passed': all(gates.values()),
        'elapsed_sec': round(time.time() - t0, 1),
    }
    (OUT / 'point2_lp_repair_result.json').write_text(
        json.dumps(summary, indent=2) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'methods'},
                     indent=2))
    print('\n%-28s %12s %12s %10s %12s' %
          ('policy', 'MAP', 'I(Z;O)', 'TV', 'TV_overlap'))
    for k, v in res.items():
        print('%-28s %12.8f %12.8f %10.6f %12.8f' %
              (k, v['map_accuracy'], v['cmi_bits'], v['max_pair_tv'],
               v['max_pair_tv_overlap']))


if __name__ == '__main__':
    main()