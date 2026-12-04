#!/usr/bin/env python3
"""Step 03 -- observed support sets and the realised placement-channel rate.

Step 02 measured how much freedom the scheduler HAD (|F_i|).  Step 03 measures
how much of it it actually USED -- that used part is what leaks.

Decision unit = one GPU instance placement (~4.6M).  Elements:
  M = machine           (compute)
  T = card type         (compute, coarse)
  U = user              (tenant)
  A = workload tag      (algorithm proxy, 9.7% of jobs are tagged)
  D = group tag         (data/input proxy, "similar entry scripts / data
                         sources and sinks" per trace README)
  R = gpu request bucket

Plug-in entropies from empirical counts (with the Miller bias correction noted
per stratum, because strata are finite):
  H(M)                 marginal placement entropy
  H(M|U)               freedom left once the user is known
  I(M;A|U)=H(M|U)-H(M|U,A)   bits per decision the PLACEMENT carries about the
                       algorithm class beyond the user identity
  I(M;D|U), I(M;T|U,A)       same for the data proxy and the compute side
  -> the pairwise I(*;*) matrix among (A, D, T, U) is the T3 coupling table,
     measured rather than assumed.

Support sets (empirical "cells" for L2's weak form):
  S(x) = {m : some instance with feature value x landed on m}, |S(x)| per
  x in {U, T, A, D, (U,T), (A,T), (U,A)}.

Reported alongside: mean log2|F_dyn| from step 02 = the AVAILABLE rate of the
placement channel, so the two runs together give (available, realised).
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

import common as C

GPU_TYPES = ["CPU", "MISC", "P100", "T4", "V100", "V100M32"]
MILLER = 0.5 / np.log(2.0)          # ~0.7216 nats -> bits: see bias_bits below


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def bias_bits(k, n):
    """Miller-Madow correction for a distribution over k bins with n samples,
    expressed in bits (per stratum, averaged externally)."""
    return (k - 1) / (2.0 * n * np.log(2.0)) if n > 0 else 0.0


def cond_entropy(df, cond, target, return_nk=False):
    """H(target | cond) in bits, plus the average stratum size / bin count so
    the reader can judge how much of the number is finite-sample noise."""
    keys = cond if isinstance(cond, list) else ([cond] if cond else [])
    if not keys:
        v = df[target].value_counts(normalize=True)
        h = float(-(v * np.log2(v)).sum())
        k, n = len(v), int(v.sum() and df[target].count())
        b = bias_bits(k, n)
        if return_nk:
            return max(h - b, 0.0), dict(n_strata=1, mean_n=float(n),
                                         median_n=float(n), mean_k=float(k),
                                         bias_bits=round(b, 4))
        return max(h - b, 0.0)

    lvl = list(range(len(keys)))
    g = df.groupby(keys + [target], observed=True).size().rename("n")
    tot = g.groupby(level=lvl).sum().rename("N")       # stratum size
    k = g.groupby(level=lvl).size().rename("K")        # bins used in stratum
    p = g / tot                                        # conditional pmf
    ent = -(p * np.log2(p)).groupby(level=lvl).sum()   # H(target|c)
    w = tot / tot.sum()
    b = ((k - 1) / (2.0 * tot * np.log(2.0))).clip(lower=0)
    h = float((w * (ent - b)).sum())
    if return_nk:
        return max(h, 0.0), dict(n_strata=int(len(tot)),
                                 mean_n=float(tot.mean()),
                                 median_n=float(tot.median()),
                                 mean_k=float(k.mean()),
                                 bias_bits=float((w * b).sum()))
    return max(h, 0.0)


def main():
    log("loading normalised tables")
    mc = pd.read_csv(f"{C.NORM}/machines.csv.gz")
    jb = pd.read_csv(f"{C.NORM}/jobs.csv.gz")
    tk = pd.read_csv(f"{C.NORM}/tasks.csv.gz")
    ins = pd.read_csv(f"{C.NORM}/instances.csv.gz")
    tg = pd.read_csv(f"{C.NORM}/tags.csv.gz")

    ins = ins[ins["is_gpu"] == 1].copy()
    log(f"GPU instance placements = {len(ins):,}")

    type_of = dict(zip(mc["machine_id"], mc["gpu_type"]))
    ins["T"] = ins["machine_id"].map(type_of)
    ins["R"] = pd.cut(ins["gpu_pct"], [-0.001, 25, 50, 100, 200, 400, 800],
                      labels=["<=0.25", "<=0.5", "<=1", "<=2", "<=4", "<=8"])

    # instance -> task -> gpu_type assigned, plan
    tkey = tk.drop_duplicates(["job_name", "task_name"], keep="first")[
        ["job_name", "task_name", "plan_gpu", "gpu_type", "gpu_type_id", "job_id"]]
    ins = ins.merge(tkey, on=["job_name", "task_name"], how="left")

    # instance -> job -> user + tag row (job_uid)
    jb_k = jb[["job_name", "job_uid", "user"]].drop_duplicates("job_name")
    ins = ins.merge(jb_k, on="job_name", how="left")
    tg_k = tg[["job_uid", "gpu_type_spec", "group", "workload"]].drop_duplicates("job_uid")
    ins = ins.merge(tg_k, on="job_uid", how="left")

    ins["U"] = ins["user"].fillna("__na__")
    ins["A"] = ins["workload"].replace("", np.nan).fillna("__untagged__")
    ins["D"] = ins["group"].replace("", np.nan).fillna("__nogroup__")
    ins["spec"] = ins["gpu_type_spec"].replace("", np.nan).fillna("__none__")
    ins["M"] = ins["machine_id"].astype("int32")

    out = {"n_placements": int(len(ins)),
          "n_machines_seen": int(ins["M"].nunique()),
          "coverage": {
              "user": round(float((ins["user"].notna()).mean() * 100), 3),
              "workload_tagged": round(float((ins["A"] != "__untagged__").mean() * 100), 3),
              "group_tagged": round(float((ins["D"] != "__nogroup__").mean() * 100), 3),
              "gpu_type_spec_given": round(float((ins["spec"] != "__none__").mean() * 100), 3),
              "type_assigned": round(float(ins["gpu_type"].notna().mean() * 100), 3)},
          "A_values": ins["A"].value_counts().head(12).to_dict(),
          "T_values": ins["T"].value_counts().to_dict()}

    # ------------------------------------------------------------ entropies
    log("entropies")
    tagged = ins[ins["A"] != "__untagged__"]
    grouped = ins[ins["D"] != "__nogroup__"]
    sub = tagged if len(tagged) else ins

    H = {}
    for name, frame, cond, target in [
        ("H_M", ins, None, "M"),
        ("H_M_given_U", ins, ["U"], "M"),
        ("H_M_given_U_T", ins, ["U", "T"], "M"),
        ("H_M_given_U_A", sub, ["U", "A"], "M"),
        ("H_M_given_A", sub, ["A"], "M"),
        ("H_M_given_U_D", grouped, ["U", "D"], "M"),
        ("H_M_given_D", grouped, ["D"], "M"),
        ("H_M_given_U_A_T_R", sub, ["U", "A", "T", "R"], "M"),
    ]:
        h, meta = cond_entropy(frame, cond, target, return_nk=True)
        H[name] = {"bits": round(h, 4), **{k: round(v, 4) for k, v in meta.items()}}
        log(f"  {name:18s} = {h:6.3f} bits   (strata={meta['n_strata']}, "
            f"median_n={meta['median_n']:.0f}, mean_k={meta['mean_k']:.1f}, "
            f"bias={meta['bias_bits']:.3f})")

    def mi(a, b, frame, cond):
        ha = cond_entropy(frame, cond, a) if cond else cond_entropy(frame, None, a)
        cab = (cond if isinstance(cond, list) else ([cond] if cond else [])) + [b]
        hb = cond_entropy(frame, cab, a)
        return round(max(ha - hb, 0.0), 4), round(ha, 4), round(hb, 4)

    out["entropies_bits"] = H
    out["mutual_information_bits"] = {
        "I(M;A|U)": mi("M", "A", sub, ["U"]),
        "I(M;D|U)": mi("M", "D", grouped, ["U"]),
        "I(M;T|U)": mi("M", "T", ins, ["U"]),
        "I(M;R|U,T)": mi("M", "R", ins, ["U", "T"]),
        "I(M;A|U,T)": mi("M", "A", sub, ["U", "T"]),
    }
    # three-element coupling among the TAGS themselves (T3 interface):
    tag_frame = ins[ins["A"] != "__untagged__"]
    out["element_element_mi"] = {
        "I(A;T)": mi("A", "T", tag_frame, None),
        "I(A;D)": mi("A", "D", tag_frame, None),
        "I(A;U)": mi("A", "U", tag_frame, None),
        "I(D;T)": mi("D", "T", ins[ins["D"] != "__nogroup__"], None),
        "I(U;T)": mi("U", "T", ins, None),
        "I(D;A|T)": mi("D", "A", tag_frame, ["T"]),
    }

    # ----------------------------------------------------------- support sets
    log("support sets")
    supp = {}
    for name, keys, frame in [
        ("per_user", ["U"], ins),
        ("per_type", ["T"], ins),
        ("per_workload", ["A"], sub),
        ("per_group", ["D"], grouped),
        ("per_user_type", ["U", "T"], ins),
        ("per_workload_type", ["A", "T"], sub),
        ("per_user_workload", ["U", "A"], sub),
    ]:
        g = frame.groupby(keys, observed=True)["M"]
        s = pd.DataFrame({"n": g.size(), "support": g.nunique()})
        s.to_csv(f"{C.SUPP}/support_{name}.csv.gz")
        supp[name] = {"cells": int(len(s)),
                      "support_mean": round(float(s["support"].mean()), 2),
                      "support_median": float(s["support"].median()),
                      "support_p90": float(s["support"].quantile(.90)),
                      "support_max": float(s["support"].max()),
                      "cells_support_le4": int((s["support"] <= 4).sum()),
                      "cells_support_le16": int((s["support"] <= 16).sum()),
                      "cells_support_1": int((s["support"] == 1).sum()),
                      "log2_support_weighted_bits": round(float(
                          (s["n"] / s["n"].sum() * np.log2(s["support"].clip(lower=1))
                           ).sum()), 4)}
    out["support"] = supp

    # ------------------------------------------------ available vs realised
    fa = pd.read_csv(f"{C.FEAS}/task_feasible_plc.csv.gz",
                     usecols=["task_id", "n_F_dyn"])
    fa["log2F"] = np.log2(fa["n_F_dyn"].clip(lower=1))
    out["available_rate_bits"] = {
        "mean_log2_F_dyn": round(float(fa["log2F"].mean()), 4),
        "median_log2_F_dyn": round(float(fa["log2F"].median()), 4),
        "p05_log2_F_dyn": round(float(fa["log2F"].quantile(.05)), 4)}
    out["realised_vs_available_note"] = (
        "available = mean log2|F_dyn| over tasks (step 02); realised = "
        "H(M|U,...) per placement (this step).  Both in bits per decision.")

    with open(f"{C.SUPP}/support_coupling.json", "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    log(json.dumps({k: out[k] for k in
                    ("mutual_information_bits", "element_element_mi",
                     "available_rate_bits")}, indent=2, default=str))


if __name__ == "__main__":
    main()
