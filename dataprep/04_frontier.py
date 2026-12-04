#!/usr/bin/env python3
"""Step 04 -- the coarse-channel rate-distortion frontier (v2).

E1 (steps 01-03c) fixes the shape of the mechanism:

  * the fine layer (which machine of a type) is unpredictable -- held-out 0.50%
    against a 0.49% no-information baseline;
  * the coarse layer (which of 5 card types) is 57% -> 84% -> 89% predictable;
  * the coarse layer is pinned by POLICY, not physics: 1.74% of placements
    declare a type, yet each data group's observed type support has median 1.

So privacy is spent on the coarse channel and the price is the utility loss of
moving a profile off its habitual card, which makes the trade a finite-alphabet
rate-distortion problem

    min_{P(tau|x)}  I(tau; X)      s.t.  E[d(X, tau)] <= Delta

for X in {algorithm tag A, tenant U, data group D}.  Blahut-Arimoto traces the
whole frontier and its Lagrangian form is the randomiser a scheduler would run:

    P*(tau|x) = Q(tau) exp(-beta d(x,tau)) / sum_{tau' in S_x} Q(tau') exp(-beta d(x,tau'))
    Q        <- sum_x p(x) P*(tau|x)

v2/v3 differences (the v1 numbers were unusable):
  * no hand-made beta=0 endpoint -- the low-rate end is a real BA optimum, so
    the curve is monotone and the beta->0 limit is the SUPPORT FLOOR, which is
    the interesting quantity (eps = 0 is reachable only if the habitual supports
    share a common type: |and_x S_x| >= 1);
  * the capacity test is done in card-seconds, with budgets built from the fleet
    (cards of that type x span x the observed overall utilisation) and pro-rated
    to the placements a problem covers, so the units match on both sides;
  * distortion is normalised by each profile's OWN observed card type rather than
    by its fastest one.  min-normalisation priced the trace's real behaviour at
    21x-169x "waste", which is selection (which jobs went where), not cost.
    With modal-normalisation the observed policy sits at d = 1, so d < 1 points
    are readable as "privacy that is cheaper than the habit";
  * distortions are reported raw and winsorised, because cross-sectional medians
    still carry outliers (one algorithm shows a 1796x ratio).
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import pandas as pd

import common as C

FRONT = os.path.join(C.OUT, "frontier")
os.makedirs(FRONT, exist_ok=True)
LOG2 = np.log(2.0)
MIN_CELL = 500
MIN_CELL_ALT = 200
WINSOR = 20.0
BETAS = [0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.7, 1.0, 1.5,
         2.0, 3.0, 5.0, 8.0, 15.0, 30.0, 60.0, 120.0]


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


# ------------------------------------------------------------------ load -----
def load():
    mc = pd.read_csv(f"{C.NORM}/machines.csv.gz")
    jb = pd.read_csv(f"{C.NORM}/jobs.csv.gz")[["job_name", "job_uid", "user"]]
    tk = pd.read_csv(f"{C.NORM}/tasks.csv.gz")
    ins = pd.read_csv(f"{C.NORM}/instances.csv.gz")
    tg = pd.read_csv(f"{C.NORM}/tags.csv.gz")

    ins = ins[ins["is_gpu"] == 1].copy()
    tmap = mc.set_index("machine_id")["gpu_type"]
    ins["T_obs"] = ins["machine_id"].astype("int32").map(tmap).astype(str)
    tkey = tk.drop_duplicates(["job_name", "task_name"], keep="first")[
        ["job_name", "task_name", "gpu_type", "plan_gpu", "inst_num"]]
    ins = ins.merge(tkey, on=["job_name", "task_name"], how="left")
    ins = ins.merge(jb.drop_duplicates("job_name"), on="job_name", how="left")
    ins = ins.merge(tg[["job_uid", "group", "workload"]].drop_duplicates("job_uid"),
                    on="job_uid", how="left")
    ins["U"] = ins["user"].fillna("__na__")
    ins["A"] = ins["workload"].replace("", np.nan)
    ins["D"] = ins["group"].replace("", np.nan)

    dur = ins["end"] - ins["start"]
    ins["dur"] = np.where(np.isfinite(dur) & (dur > 0), dur, np.nan)
    ins["csec"] = ins["dur"] * ins["gpu_pct"] / 100.0   # card-seconds rented
    log(f"gpu placements={len(ins):,}")
    return ins, mc


# ------------------------------------------------------- per-source tables ---
def cell_table(ins, xcol, min_cell):
    """(x, type) cells: count, median duration, median card-seconds, modal type."""
    df = ins[[xcol, "T_obs", "dur", "csec"]].dropna(subset=[xcol, "dur"])
    g = (df.groupby([xcol, "T_obs"], observed=True)
           .agg(n=("dur", "size"), med_dur=("dur", "median"),
                med_csec=("csec", "median"))
           .reset_index())
    g = g[g["n"] >= min_cell]
    cnt = g.groupby(xcol, observed=True)["T_obs"].transform("size")
    g = g[cnt >= 2].copy()                      # a 1-type cell carries no trade
    return g


def build_problem(tab, xcol, cap_by_type, util_ceiling, n_all):
    """Compress the cell table into prior / support / distortion / absolute cost.

    Distortion is normalised by the profile's OWN observed (modal) card type, not
    by its fastest cell.  min-normalisation looks natural but is unusable here:
    it prices the trace's real behaviour at 21x-169x "waste", which is not a cost
    the scheduler chose -- it is the selection effect of job heterogeneity leaking
    into a cross-sectional median.  Modal-normalisation makes the observed policy
    sit at d = 1 by construction, so every number on the frontier reads as
    "how much slower/cheaper than what the cluster actually did", which is what a
    replay evaluation can defend.
    """
    xs = sorted(tab[xcol].astype(str).unique())
    ts = sorted(tab["T_obs"].unique())
    xi = {x: i for i, x in enumerate(xs)}
    ti = {t: j for j, t in enumerate(ts)}
    n, k = len(xs), len(ts)
    N = np.zeros((n, k))
    DUR = np.full((n, k), np.nan)
    CSEC = np.full((n, k), np.nan)
    for row in tab.itertuples(index=False):
        i = xi[str(getattr(row, xcol))]
        j = ti[row.T_obs]
        N[i, j] = row.n
        DUR[i, j] = row.med_dur
        CSEC[i, j] = row.med_csec
    ok = N > 0
    obs = np.argmax(np.where(ok, N, -1), axis=1)      # trace's own decision
    rows = np.arange(n)
    base_dur = DUR[rows, obs][:, None]
    base_csec = CSEC[rows, obs][:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        D_dur = np.where(ok & np.isfinite(base_dur) & (base_dur > 0),
                         DUR / base_dur, np.inf)
        D_csec = np.where(ok & np.isfinite(base_csec) & (base_csec > 0),
                          CSEC / base_csec, np.inf)
    # cells whose reference median is unusable: drop them from the problem
    ok = ok & np.isfinite(D_dur) & np.isfinite(D_csec)
    bad = ~ok.any(axis=1)
    CSEC = np.nan_to_num(CSEC, nan=0.0, posinf=0.0)
    ntot = float(N[~bad].sum())
    p = N[~bad].sum(axis=1) / ntot
    out = dict(xs=[x for i, x in enumerate(xs) if not bad[i]], ts=ts,
               ok=ok[~bad], N=N[~bad], CSEC=CSEC[~bad], p=p[~bad],
               obs=obs[~bad], D_dur=D_dur[~bad], D_csec=D_csec[~bad],
               dur_raw=DUR[~bad], csec_raw=CSEC[~bad], ntot=ntot,
               dropped=int(bad.sum()))
    # per-type card-second budget = cards of that type x span x a common
    # utilisation ceiling (what the fleet could deliver, not what history used),
    # pro-rated to the share of placements this problem actually covers.
    frac = ntot / max(n_all, 1)
    out["budget_csec"] = np.array([cap_by_type.get(t, 0.0) * util_ceiling * frac
                                   for t in out["ts"]])
    out["budget_frac"] = frac
    out["common_types"] = [ts[j] for j in np.where(np.all(out["ok"], axis=0))[0]]
    return out


# ------------------------------------------------------- Blahut-Arimoto -----
def blahut(prob, beta, D, iters=20000, tol=1e-13):
    ok = prob["ok"]
    p = prob["p"]
    Dm = np.where(ok, D, 1e30)
    K = np.where(ok, np.exp(-beta * (Dm - np.where(ok, Dm, 0).min(axis=1, keepdims=True))), 0.0)
    q = p @ K
    q = q / max(q.sum(), 1e-300)
    P = None
    resid = np.inf
    for _ in range(iters):
        M = K * q
        Z = M.sum(axis=1, keepdims=True)
        P = M / np.maximum(Z, 1e-300)
        qn = p @ P
        qn = qn / max(qn.sum(), 1e-300)
        resid = float(np.abs(qn - q).max())
        q = qn
        if resid < tol:
            break
    with np.errstate(divide="ignore", invalid="ignore"):
        lq = np.where(q > 0, np.log(np.maximum(q, 1e-300)), 0.0)
        R = float((p[:, None] * P * (np.log(np.maximum(P, 1e-300)) - lq)).sum()) / LOG2
    Ed = float((p[:, None] * P * np.where(ok, D, 0.0)).sum())
    return P, max(R, 0.0), Ed, q, resid


def channel_bits(prob, P, D):
    """Rate / distortion / Bayes accuracy / overflow of an explicit channel."""
    q = prob["p"] @ P
    with np.errstate(divide="ignore", invalid="ignore"):
        lq = np.where(q > 0, np.log(np.maximum(q, 1e-300)), 0.0)
        R = float((prob["p"][:, None] * P * (np.log(np.maximum(P, 1e-300)) - lq)).sum()) / LOG2
    Ed = float((prob["p"][:, None] * P * np.where(prob["ok"], D, 0.0)).sum())
    sec, over = capacity(prob, P)
    return dict(leakage_bits=max(R, 0.0), distortion=Ed, map_acc=map_acc(prob, P),
                capacity_overflow=over, implementable=bool(over <= 1e-3),
                q_type=dict(zip(prob["ts"], np.round(q / max(q.sum(), 1e-300), 4))))


def map_acc(prob, P):
    J = prob["p"][:, None] * np.where(prob["ok"], P, 0.0)
    return float(J.max(axis=0).sum())


def capacity(prob, P):
    """Induced card-seconds per type vs what the fleet delivered there."""
    C_ = np.where(prob["ok"], prob["CSEC"], 0.0)
    sec = prob["ntot"] * ((prob["p"][:, None] * P) * C_).sum(axis=0)
    b = prob["budget_csec"]
    over = np.maximum(sec - b, 0.0)
    return sec, float(over.sum() / max(b.sum(), 1e-12))


def winsor(D, cap):
    return np.where(np.isfinite(D), np.minimum(D, cap), np.inf)


# ------------------------------------------------------------- run one X -----
def run_x(ins, xcol, name, cap_by_type, util_ceiling, n_all):
    out = {"source": name}
    for min_cell in (MIN_CELL, MIN_CELL_ALT):
        tab = cell_table(ins, xcol, min_cell)
        if tab.empty:
            continue
        prob = build_problem(tab, xcol, cap_by_type, util_ceiling, n_all)
        n = len(prob["p"])
        obs_P = np.zeros_like(prob["D_dur"])
        obs_P[np.arange(n), prob["obs"]] = 1.0            # the trace's habit
        for dname in ("D_dur", "D_csec"):
            for wcap in (None, WINSOR):
                D = prob[dname]
                if wcap is not None:
                    D = winsor(D, wcap)
                rows, resid_max = [], 0.0
                for beta in BETAS:
                    P, R, Ed, q, res = blahut(prob, beta, D)
                    resid_max = max(resid_max, res)
                    sec, over = capacity(prob, P)
                    qs = q / max(q.sum(), 1e-300)
                    rows.append(dict(beta=beta, leakage_bits=R, distortion=Ed,
                                     map_acc=map_acc(prob, P), residual=res,
                                     capacity_overflow=over,
                                     implementable=bool(over <= 1e-3),
                                     q_type=dict(zip(prob["ts"], np.round(qs, 4))),
                                     sec_type=dict(zip(
                                         prob["ts"], np.round(
                                             sec / max(sec.sum(), 1e-12), 4)))))
                # the per-type budget is a fleet-level object while a problem only
                # covers a slice of the placements, so the observed channel itself
                # can show an overflow.  Judge implementability as "no worse than
                # what the cluster already did", which cancels that mismatch.
                obs = channel_bits(prob, obs_P, D)
                for r in rows:
                    r["overflow_vs_obs"] = r["capacity_overflow"] - obs["capacity_overflow"]
                    r["implementable_rel"] = bool(r["overflow_vs_obs"] <= 1e-3)
                # keep only the monotone head of the curve: a point that pays less
                # than its predecessor while leaking less is a convergence failure
                # of the iteration, not a better mechanism.
                mono, best_d = [], np.inf
                for r in rows:
                    if r["distortion"] <= best_d + 1e-9:
                        mono.append(r)
                        best_d = r["distortion"]
                floor, top = mono[0], mono[-1]
                impl = [r for r in mono if r["implementable_rel"]]
                uni_P = prob["ok"].astype(float)
                uni_P /= uni_P.sum(axis=1, keepdims=True)          # max privacy, no padding
                uni = channel_bits(prob, uni_P, D)
                am = np.argmin(np.where(prob["ok"], D, np.inf), axis=1)
                argmin_P = np.zeros_like(D)
                argmin_P[np.arange(n), am] = 1.0
                cheapest = channel_bits(prob, argmin_P, D)
                out.setdefault("problems", []).append(dict(
                    min_cell=min_cell, dist=dname, winsor=wcap,
                    n_symbols=n, n_types=len(prob["ts"]),
                    dropped_symbols=prob["dropped"],
                    placements=float(prob["ntot"]),
                    budget_frac=round(prob["budget_frac"], 6),
                    common_types=prob["common_types"],
                    ba_max_residual=resid_max,
                    n_points=len(mono), n_points_raw=len(rows),
                    obs=obs, uniform_support=uni, cheapest_cell=cheapest,
                    floor=floor, tip=top, n_implementable=len(impl),
                    best_impl=(impl[-1] if impl else None),
                    xs=prob["xs"], ts=prob["ts"], frontier=rows, curve=mono))
                log(f"{name}/{dname}/mc{min_cell}/w{wcap}: k={n} "
                    f"cap_types={prob['common_types']} "
                    f"obs={obs['leakage_bits']:.3f}b(acc {obs['map_acc']:.3f}) "
                    f"floor={floor['leakage_bits']:.4f}b(d {floor['distortion']:.2f}) "
                    f"uni={uni['leakage_bits']:.4f}b(d {uni['distortion']:.2f}) "
                    f"cheap={cheapest['leakage_bits']:.3f}b(d {cheapest['distortion']:.2f}) "
                    f"tip={top['leakage_bits']:.3f}b(d {top['distortion']:.2f}) "
                    f"impl={len(impl)}/{len(mono)} resid={resid_max:.1e}")
    return out


# ------------------------------------------------------------------ main -----
def main():
    ins, mc = load()
    gpu = mc[mc["cap_gpu"] > 0]
    span = float(ins["end"].max() - ins["start"].min())
    cap = gpu.groupby("gpu_type")["cap_gpu"].sum()
    demand = ins.groupby("T_obs")["csec"].sum()
    cap_s = (cap * span).astype(float)
    util_ceiling = float(demand.sum() / cap_s.sum())
    cap_by_type = {k: float(v) for k, v in cap_s.items()}
    n_all = float(len(ins))
    res = {"span_days": span / 86400.0,
           "cards_by_type": {k: int(v) for k, v in cap.items()},
           "capacity_share": {k: float(v / cap_s.sum()) for k, v in cap_s.items()},
           "demand_share": {k: float(v / demand.sum()) for k, v in demand.items()},
           "delivered_csec_by_type": {k: float(v) for k, v in demand.items()},
           "utilisation_overall": util_ceiling,
           "utilisation_by_type": {k: float(demand.get(k, 0) / cap_s[k])
                                   for k in cap_s.index},
           "placements_gpu": int(len(ins)),
           "min_cell": MIN_CELL, "min_cell_alt": MIN_CELL_ALT,
           "winsor": WINSOR}
    log(f"overall card-time utilisation ceiling used for budgets: {util_ceiling:.4f}")
    for xcol, nm in (("A", "algo"), ("U", "tenant"), ("D", "datagroup")):
        res[nm] = run_x(ins, xcol, nm, cap_by_type, util_ceiling, n_all)
    with open(f"{FRONT}/frontier.json", "w") as fh:
        json.dump(res, fh, indent=2, default=str)
    rows = []
    for nm in ("algo", "tenant", "datagroup"):
        for pr in res[nm].get("problems", []):
            for c in pr["curve"]:
                rows.append(dict(
                    source=nm, dist=pr["dist"], mc=pr["min_cell"],
                    winsor=("" if pr["winsor"] is None else pr["winsor"]),
                    symbols=pr["n_symbols"],
                    common_types="|".join(pr["common_types"]),
                    obs_bits=round(pr["obs"]["leakage_bits"], 5),
                    obs_acc=round(pr["obs"]["map_acc"], 4),
                    obs_over=round(pr["obs"]["capacity_overflow"], 5),
                    uni_bits=round(pr["uniform_support"]["leakage_bits"], 5),
                    cheap_bits=round(pr["cheapest_cell"]["leakage_bits"], 5),
                    cheap_d=round(pr["cheapest_cell"]["distortion"], 4),
                    beta=c["beta"], leakage_bits=round(c["leakage_bits"], 5),
                    distortion=round(c["distortion"], 4),
                    map_acc=round(c["map_acc"], 4),
                    capacity_overflow=round(c["capacity_overflow"], 5),
                    overflow_vs_obs=round(c["overflow_vs_obs"], 5),
                    implementable=c["implementable_rel"],
                    residual=f"{c['residual']:.2e}"))
    pd.DataFrame(rows).to_csv(f"{FRONT}/frontier_table.csv", index=False)
    log("frontier.json / frontier_table.csv written")


if __name__ == "__main__":
    main()
