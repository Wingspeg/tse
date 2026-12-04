#!/usr/bin/env python3
"""Step 05 -- fill the EMPIRICAL-ADVERSARY columns of the main table.

Step 04 produced the THEORY side of the frontier: the rate-distortion optimum
P*(tau|x) and its mutual information I(tau;X), both read off measured tables.  The
evaluation draft forbids a formula from certifying itself, so every frontier point
also needs an attacker that is FITTED ON DATA and held out:

  eps_theory  = I(tau;X) under the channel, at step 04's prior p (retained cells)
  eps_phat    = the same channel at the prior p_hat implied by the placements the
                attacker actually scores.  Reporting only one of them would make
                the two columns differ by a nuisance: step 04 weights a profile by
                its n>=MIN_CELL cells, this script scores every placement of a
                covered profile.  The gap eps_theory - eps_phat IS that weighting
                difference, and it is reported instead of being argued away.
  acc         = modal predictor of X from (tau, side info), fit on one half of
                the placements and scored on the other, both directions averaged
  eps_heldout = H_holdout(X) - out-of-sample cross-entropy of X given the cell
  eps_net     = eps_heldout minus the estimator's own NULL floor, measured by
                re-running the identical estimator on permuted labels.  A smoothed
                conditional-entropy estimator has a NEGATIVE bias (it reports less
                than zero for an independent pair); without the floor a 158-label
                target reads 0.0000 and looks like safety when it is attenuation.

Points are channels, and the first two are NOT the same thing -- conflating them
was a bug in an earlier draft of this script:
  "trace" the assignment the cluster actually made (tau = observed type per
            placement; the honest B0, and the only point at which the fine-layer
            tier R4 exists, because a sampled type has no machine underneath it)
  "modal" the profile's HABITUAL type for every placement -- step 04's "obs"
  "uni"   uniform over each profile's habitual support  (support-floor end)
  "cheap" argmin distortion          (utility-optimal end: scheduler runs greedy)
  beta    Blahut-Arimoto optima on the frontier

Tiers follow the numbered-capability convention.  R1-R3 hold the observation
(card type) fixed and add background knowledge; R4 swaps the observation for the
fine layer (machine id) -- the attacker-side test of the claim that the free
randomness lives where nothing can be read; R5 conditions on the tenant identity,
the only tier that can answer "does the channel say WHAT is computed beyond WHO
computes it?".  R5 is meaningless when the target is the tenant, so it is skipped
there.  Comparisons with eps_theory are only valid at R1: adding side information
can only raise the measurable quantity, so R2/R3/R5 rows are an increment table,
not a check, and R4 is bounded below by R1 through the data-processing inequality
(card type is a function of machine id) -- an R4 value UNDER R1 means attenuation.
"""
from __future__ import annotations

import importlib
import json
import os
import time

import numpy as np
import pandas as pd

F = importlib.import_module("04_frontier")      # load / cell_table / build_problem / blahut
C = F.C

ATT = os.path.join(C.OUT, "adversary")
os.makedirs(ATT, exist_ok=True)

MIN_CELL, WINSOR, DIST = F.MIN_CELL, F.WINSOR, "D_dur"
ALPHA = 0.5                     # Jeffreys; the floor is measured, not assumed
POINTS = ["trace", "modal", "uni", "cheap", 0.002, 0.1, 0.35, 1.0, 2.0, 5.0,
          30.0, 120.0]
SEEDS = [0, 1, 2, 3, 4]
NULL_RUNS = 3
CHUNK = 1_000_000
MACHINE, USER = "__machine__", "__user__"
TIERS = [("R1", "card type alone", []),
         ("R2", "+ request size", ["size"]),
         ("R3", "+ arrival hour", ["size", "hour"]),
         ("R4", "machine id (fine layer; trace only)", [MACHINE]),
         ("R5", "card type + tenant identity", [USER])]


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def codes_of(values):
    """Dense integer codes computed ONCE over the whole frame.

    Per-frame factorisation would mismatch any level absent from one half, which
    silently changes the conditioning cell between the train and the test fold.
    """
    codes, cats = pd.factorize(pd.Series(values).astype(str))
    return codes.astype(np.int64), int(len(cats))


def fit_score(tr_cell, te_cell, tr_y, te_y, n_cell, n_y):
    """Modal accuracy and out-of-sample cross-entropy of Y given the cell."""
    tr_cell = np.asarray(tr_cell, dtype=np.int64)
    te_cell = np.asarray(te_cell, dtype=np.int64)
    tr_y = np.asarray(tr_y, dtype=np.int64)
    te_y = np.asarray(te_y, dtype=np.int64)
    cnt = np.bincount(tr_cell * n_y + tr_y, minlength=n_cell * n_y
                      ).reshape(n_cell, n_y).astype(float)
    marg = cnt.sum(axis=0)
    tot = cnt.sum(axis=1, keepdims=True)
    empty = (tot[:, 0] == 0)                      # cell unseen in train -> use prior
    cnt[empty] = marg[None, :]
    tot[empty, 0] = marg.sum()
    P = (cnt + ALPHA) / (tot + ALPHA * n_y)       # Jeffreys
    acc = float((cnt.argmax(axis=1)[te_cell] == te_y).mean())
    ce = float(-np.log2(P[te_cell, te_y]).mean())
    pt = np.bincount(te_y, minlength=n_y).astype(float)
    pt = np.maximum(pt / max(pt.sum(), 1.0), 1e-12)
    H_te = float(-(pt * np.log2(pt)).sum())       # entropy of the SCORED target
    return acc, ce, H_te


def cross_fit(cell, y, fold, n_cell, n_y):
    """Symmetric 2-fold: fit both directions and average."""
    a = fold == 0
    acc, ce, H = fit_score(cell[a], cell[~a], y[a], y[~a], n_cell, n_y)
    acc2, ce2, H2 = fit_score(cell[~a], cell[a], y[~a], y[a], n_cell, n_y)
    return (acc + acc2) / 2.0, (ce + ce2) / 2.0, (H + H2) / 2.0


def channel_matrix(prob, obs_P, point, D):
    """The channel as a row-stochastic matrix (rows = profiles of the problem)."""
    if point == "trace":
        Ns = np.where(prob["ok"], prob["N"], 0.0)          # what the cluster did,
        return Ns / np.maximum(Ns.sum(axis=1, keepdims=True), 1.0)   # profile-wise
    if point == "modal":
        return obs_P
    if point == "cheap":
        am = np.argmin(np.where(prob["ok"], D, np.inf), axis=1)
        A = np.zeros_like(D)
        A[np.arange(len(am)), am] = 1.0
        return A
    if point == "uni":
        U = prob["ok"].astype(float)
        return U / np.maximum(U.sum(axis=1, keepdims=True), 1.0)
    P, _R, _Ed, _q, _res = F.blahut(prob, float(point), D)
    return P / np.maximum(P.sum(axis=1, keepdims=True), 1e-300)


def sample_tau(sym_idx, P, tau_obs, rng):
    """One realisation of the mechanism, over every placement it covers."""
    tau = np.asarray(tau_obs, dtype=np.int64).copy()
    cov = np.flatnonzero(sym_idx >= 0)
    for s in range(0, len(cov), CHUNK):
        idx = cov[s:s + CHUNK]
        c = np.cumsum(P[sym_idx[idx]], axis=1)
        u = rng.random((idx.size, 1))
        tau[idx] = (u > c).sum(axis=1)
    return tau


def main():
    ins, mc = F.load()
    gpu = mc[mc["cap_gpu"] > 0]
    span = float(ins["end"].max() - ins["start"].min())
    cap_s = (gpu.groupby("gpu_type")["cap_gpu"].sum() * span).astype(float)
    util = float(ins["csec"].sum() / cap_s.sum())
    cap_by_type = {k: float(v) for k, v in cap_s.items()}
    n_all = float(len(ins))
    log(f"utilisation ceiling {util:.4f} (same expression step 04 used)")

    # fold by placement identity, not by row order: a split that depends on row
    # order would move silently whenever the tables are re-sorted.
    h = pd.util.hash_pandas_object(
        ins["job_name"].astype(str) + "|" + ins["task_name"].astype(str) + "|"
        + ins["machine_id"].astype(str), index=False)
    fold = (h % 2).astype(np.int64).values

    size_codes, k_size = codes_of(pd.cut(ins["plan_gpu"].fillna(0).astype(float),
                                         [-0.1, 1, 3, 7, np.inf],
                                         labels=["1", "2-3", "4-7", "8+"]))
    hour_codes, k_hour = codes_of(((ins["start"] // 3600) % 24).astype(int))
    mach_codes, k_mach = codes_of(ins["machine_id"])
    user_codes, k_user = codes_of(ins["U"])
    side_arr = {"size": (size_codes, k_size), "hour": (hour_codes, k_hour)}
    log(f"side-info alphabets: size={k_size} hour={k_hour} machine={k_mach} "
        f"user={k_user}")

    out = {"min_cell": MIN_CELL, "winsor": WINSOR, "dist": DIST, "alpha": ALPHA,
           "points": [str(p) for p in POINTS], "n_seeds": len(SEEDS),
           "null_runs": NULL_RUNS, "utilisation": util,
           "placements_all": int(len(ins)),
           "tiers": [[a, b] for a, b, _ in TIERS], "rows": [], "floors": []}

    for xcol, nm in (("A", "algo"), ("U", "tenant"), ("D", "datagroup")):
        tab = F.cell_table(ins, xcol, MIN_CELL)
        prob = F.build_problem(tab, xcol, cap_by_type, util, n_all)
        D = F.winsor(prob[DIST], WINSOR)
        sym = {x: i for i, x in enumerate(prob["xs"])}
        mapped = ins[xcol].astype(str).map(sym)
        y = np.where(mapped.notna().values,
                     mapped.fillna(-1).values.astype(np.int64), -1)
        n_y = len(prob["xs"])                       # target alphabet == model's
        keep = np.flatnonzero(y >= 0)
        t_pos = {t: j for j, t in enumerate(prob["ts"])}
        obs_tau = ins["T_obs"].astype(str).map(t_pos)
        tau_obs = np.where(obs_tau.notna().values,
                           obs_tau.fillna(0).values.astype(np.int64), 0)
        obs_P = np.zeros_like(D)
        obs_P[np.arange(len(prob["obs"])), prob["obs"]] = 1.0
        k_types = len(prob["ts"])

        # the SAME channel evaluated at the prior the attacker actually sees
        csym = np.bincount(y[keep], minlength=n_y).astype(float)
        prob_h = dict(prob)
        prob_h["p"] = csym / max(csym.sum(), 1.0)
        prob_h["ntot"] = float(csym.sum())
        obs_th = F.channel_bits(prob, obs_P, D)
        log(f"{nm}: symbols(target)={n_y} types={k_types} "
            f"scored={keep.size:,}/{len(ins):,} ({keep.size / len(ins):.3f})")

        chance_acc, _, H_X = cross_fit(np.zeros(keep.size, dtype=np.int64),
                                       y[keep], fold[keep], 1, n_y)
        log(f"{nm}: chance={chance_acc:.4f} H(X)={H_X:.4f}b")

        # ---- per-tier cells for the trace channel + the estimator's null floor --
        tier_cell, tier_ncell, tier_what = {}, {}, {}
        for ti, (tier, tname, prior) in enumerate(TIERS):
            if prior == [USER] and xcol == "U":
                continue                             # conditioning on the target
            if prior == [MACHINE]:
                tier_cell[tier], tier_ncell[tier] = mach_codes, k_mach
                tier_what[tier] = "machine id (fine layer)"
                continue
            side, k_side = np.zeros(len(ins), dtype=np.int64), 1
            what = "card type"
            for cname in prior:
                if cname == USER:
                    cc, kc = user_codes, k_user
                    what = "card type + tenant id"
                else:
                    cc, kc = side_arr[cname]
                    what += " + " + ("request size" if cname == "size"
                                     else "arrival hour")
                side = side * kc + cc
                k_side *= kc
            tier_cell[tier] = tau_obs * k_side + side
            tier_ncell[tier] = k_types * k_side
            tier_what[tier] = what
        floor = {}
        for tier, cell in tier_cell.items():
            vals = []
            for p in range(NULL_RUNS):
                yp = np.random.default_rng(4251 + p).permutation(y[keep])
                _a, ce, H = cross_fit(cell[keep], yp, fold[keep],
                                      tier_ncell[tier], n_y)
                vals.append(H - ce)
            floor[tier] = float(np.mean(vals))
            out["floors"].append(dict(source=nm, tier=tier, alpha=ALPHA,
                                      n_cells=tier_ncell[tier],
                                      n_cells_populated=int(np.unique(
                                          cell[keep]).size),
                                      null_eps=round(floor[tier], 4),
                                      null_eps_sd=round(float(np.std(vals)), 4),
                                      n_y=n_y, n_scored=int(keep.size)))
            log(f"{nm} {tier} NULL floor = {floor[tier]:+.4f} bits")

        for point in POINTS:
            real = (point == "trace")
            P = channel_matrix(prob, obs_P, point, D)
            th = F.channel_bits(prob, P, D)
            thh = F.channel_bits(prob_h, P, D)
            seed_num = int(float(point) * 1000) if not isinstance(point, str) else 0
            for ti, (tier, tname, prior) in enumerate(TIERS):
                if tier not in tier_cell:
                    continue
                if prior == [MACHINE] and not real:
                    continue                         # sampled type has no machine
                n_cell = tier_ncell[tier]
                varied = (not real) and point not in ("modal", "cheap")
                nrun = len(SEEDS) if varied else 1
                accs, eps_ho = [], []
                mult = n_cell // k_types
                for r_i in range(nrun):
                    if prior == [MACHINE]:
                        cell = mach_codes
                    else:
                        tau = (tau_obs if real else sample_tau(
                            y, P, tau_obs,
                            np.random.default_rng(
                                7919 * (r_i + 1) + 131 * ti + seed_num)))
                        cell = (tau.astype(np.int64) * mult
                                + (tier_cell[tier] % mult)) if mult > 1 \
                            else tau.astype(np.int64)
                    c = cell[keep]
                    a, ce, H = cross_fit(c, y[keep], fold[keep], n_cell, n_y)
                    accs.append(a)
                    eps_ho.append(H - ce)
                net = float(np.mean(eps_ho)) - floor[tier]
                row = dict(source=nm, point=str(point), tier=tier,
                           observation=tier_what[tier], side_info=tname,
                           n_symbols=n_y, n_types=k_types, n_cells=n_cell,
                           n_scored=int(keep.size), n_runs=nrun,
                           eps_theory=round(float(th["leakage_bits"]), 4),
                           eps_theory_phat=round(float(thh["leakage_bits"]), 4),
                           gap_prior=round(float(th["leakage_bits"])
                                           - float(thh["leakage_bits"]), 4),
                           distortion=round(float(th["distortion"]), 4),
                           overflow_vs_obs=round(float(th["capacity_overflow"])
                                                 - float(obs_th["capacity_overflow"]), 4),
                           bayes_acc_theory=round(float(thh["map_acc"]), 4),
                           chance=round(float(chance_acc), 4), H_X=round(float(H_X), 4),
                           acc_mean=round(float(np.mean(accs)), 4),
                           acc_sd=round(float(np.std(accs)), 4),
                           acc_excess=round(float(np.mean(accs) - chance_acc), 4),
                           acc_lift=round(float(np.mean(accs) / max(chance_acc, 1e-9)), 3),
                           eps_null_floor=round(floor[tier], 4),
                           eps_heldout=round(float(np.mean(eps_ho)), 4),
                           eps_heldout_sd=round(float(np.std(eps_ho)), 4),
                           eps_net=round(net, 4),
                           eps_net_over_H_X=round(net / max(H_X, 1e-9), 4),
                           eps_net_minus_theory_phat=round(
                               net - float(thh["leakage_bits"]), 4))
                out["rows"].append(row)
                log(f"{nm:9s} {str(point):>6s} {tier} {row['observation']:26s} "
                    f"th={row['eps_theory']:.4f} th_p={row['eps_theory_phat']:.4f} "
                    f"net={net:+.4f} d_th={row['eps_net_minus_theory_phat']:+.4f} "
                    f"(raw={row['eps_heldout']:+.4f}+/-{row['eps_heldout_sd']:.4f} "
                    f"null={floor[tier]:+.4f}) acc={row['acc_mean']:.4f}"
                    f"+/-{row['acc_sd']:.4f} lift={row['acc_lift']:.2f} "
                    f"d={row['distortion']:.3f} over={row['overflow_vs_obs']:+.4f}")

    with open(f"{ATT}/adversary.json", "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    pd.DataFrame(out["rows"]).to_csv(f"{ATT}/adversary_table.csv", index=False)
    pd.DataFrame(out["floors"]).to_csv(f"{ATT}/estimator_floors.csv", index=False)
    log("adversary.json / adversary_table.csv / estimator_floors.csv written")


if __name__ == "__main__":
    main()
