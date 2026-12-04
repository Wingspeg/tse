#!/usr/bin/env python3
"""Step 03c -- the coarse channel.

03b says the fine placement (which machine of a type) is ~uniform over the
feasible set and carries ~0.04 bits about the algorithm tag, while step 03's
coupling table says the CARD TYPE carries 0.66 bits.  So the leakage the
proposition predicts lives in the coarse component of the decision, and the
coarse component is the part the request itself pins down.

This step measures the coarse channel on its own terms:

  H(T), I(A;T), I(U;T), I(D;T)                     -- coupling strength
  support_T(x) = #{types ever used by x}           -- coarse feasible set proxy
  rho_B_coarse = Pr[|support_T(U,A)| = 1]          -- coarse forced-decision rate
  declared_type_pct                                -- the only place where the
                                                     user, not the scheduler,
                                                     chooses the type (1.7%)
  global_mode_accuracy                             -- the no-information
                                                     baseline that 03b's 1.2%
                                                     must be compared against
  per-(A,T) table                                  -- the exchange-rate input:
                                                     which algorithm classes are
                                                     tied to which silicon
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

import common as C

LOG2 = np.log(2.0)


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def load():
    mc = pd.read_csv(f"{C.NORM}/machines.csv.gz").set_index("machine_id")
    jb = pd.read_csv(f"{C.NORM}/jobs.csv.gz")[["job_name", "job_uid", "user"]]
    tk = pd.read_csv(f"{C.NORM}/tasks.csv.gz")
    ins = pd.read_csv(f"{C.NORM}/instances.csv.gz")
    tg = pd.read_csv(f"{C.NORM}/tags.csv.gz")
    ins = ins[ins["is_gpu"] == 1].copy()
    ins["T_obs"] = ins["machine_id"].astype("int32").map(mc["gpu_type"])
    tkey = tk.drop_duplicates(["job_name", "task_name"], keep="first")[
        ["job_name", "task_name", "gpu_type", "plan_gpu", "inst_num"]]
    ins = ins.merge(tkey, on=["job_name", "task_name"], how="left")
    ins = ins.merge(jb.drop_duplicates("job_name"), on="job_name", how="left")
    ins = ins.merge(tg[["job_uid", "gpu_type_spec", "group", "workload"]]
                    .drop_duplicates("job_uid"), on="job_uid", how="left")
    ins["U"] = ins["user"].fillna("__na__")
    ins["A"] = ins["workload"].replace("", np.nan)
    ins["D"] = ins["group"].replace("", np.nan)
    ins["spec"] = ins["gpu_type_spec"].replace("", np.nan)
    ins["fold"] = (pd.util.hash_pandas_object(
        ins["job_name"].astype(str) + "|" + ins["task_name"].astype(str) + "|"
        + ins["machine_id"].astype(str), index=False) % 2).astype("int8")
    return ins.dropna(subset=["T_obs"])


def ent(s):
    p = s.value_counts(normalize=True)
    return float(-(p * np.log2(p)).sum())


def hgt(df, keys, target):
    if not keys:
        return ent(df[target])
    g = df.groupby(keys, observed=True)[target]
    p = g.value_counts(normalize=True).rename("p")
    w = g.size() / len(df)
    return float((-(p * np.log2(p)).groupby(level=list(range(len(keys)))).sum()
                  * w).sum())


def main():
    log("loading")
    ins = load()
    n = len(ins)
    out = {"n_placements": n}

    # ---------------------------------------------------------------- coupling
    a = ins[ins["A"].notna()]
    d = ins[ins["D"].notna()]
    out["H_T_bits"] = round(ent(ins["T_obs"]), 4)
    out["H_T_given_U_bits"] = round(hgt(ins, ["U"], "T_obs"), 4)
    out["H_T_given_A_bits"] = round(hgt(a, ["A"], "T_obs"), 4)
    out["H_T_given_D_bits"] = round(hgt(d, ["D"], "T_obs"), 4)
    out["H_A_bits"] = round(ent(a["A"]), 4)
    out["I(A;T)_bits"] = round(out["H_A_bits"] - hgt(a, ["T_obs"], "A"), 4)
    out["I(U;T)_bits"] = round(out["H_T_bits"] - out["H_T_given_U_bits"], 4)
    out["H_U_bits"] = round(ent(ins["U"]), 4)
    out["I(D;T)_bits"] = round(out["H_T_bits"] - out["H_T_given_D_bits"], 4)
    # is the algorithm->type coupling genuinely about the algorithm, or is it
    # carried by the user (users both pick algorithms and have type habits)?
    out["I(A;U)_bits"] = round(out["H_A_bits"] - hgt(a, ["U"], "A"), 4)
    out["I(A;T|U)_bits"] = round(hgt(a, ["U"], "A") - hgt(a, ["U", "T_obs"], "A"), 4)
    out["I(D;T|U)_bits"] = round(hgt(d, ["U"], "D") - hgt(d, ["U", "T_obs"], "D"), 4)
    out["I_note"] = ("I(A;T|U) is the algorithm-side leakage of the coarse "
                     "channel over and above the user identity; if it collapses "
                     "to ~0 the coupling is a user habit, not an algorithm trace.")
    out["MI_note"] = ("I(U;T) must be <= H(T); computed as H(T)-H(T|U). "
                      "Step 03 reported the same quantity as 0.8885 bits.")
    out["note_I_A_T"] = ("I(A;T) computed as H(A)-H(A|T); H(T|A) is reported "
                         "separately because the two are not symmetric here "
                         "(T has 5 levels, A has 9)")
    out["H_T_given_A_detail"] = out["H_T_given_A_bits"]

    # ------------------------------------------------- coarse support / forced
    for name, keys, frame in [("per_user", ["U"], ins),
                              ("per_workload", ["A"], a),
                              ("per_group", ["D"], d),
                              ("per_user_workload", ["U", "A"], a)]:
        g = frame.groupby(keys, observed=True)["T_obs"]
        s = pd.DataFrame({"n": g.size(), "support_T": g.nunique()})
        s.to_csv(f"{C.SUPP}/coarse_support_{name}.csv.gz")
        out[f"coarse_support_{name}"] = {
            "cells": int(len(s)),
            "support_mean": round(float(s["support_T"].mean()), 3),
            "support_median": float(s["support_T"].median()),
            "frac_eq_1": round(float((s["support_T"] == 1).mean()), 4),
            "frac_eq_1_weighted": round(float(
                s.loc[s["support_T"] == 1, "n"].sum() / s["n"].sum()), 4),
            "frac_ge_4": round(float((s["support_T"] >= 4).mean()), 4),
            "log2_support_weighted": round(float(
                (s["n"] / s["n"].sum() * np.log2(s["support_T"])).sum()), 4)}
        log(f"  {name:18s} cells={len(s):>8,} median|S_T|="
            f"{s['support_T'].median():.0f} P(S_T=1)="
            f"{(s['support_T']==1).mean():.3f} "
            f"wtd={out[f'coarse_support_{name}']['frac_eq_1_weighted']:.3f}")

    # who chose the type: the user (declared spec) or the scheduler?
    out["declared_type"] = {
        "placement_pct": round(float(ins["spec"].notna().mean() * 100), 4),
        "by_spec": ins["spec"].value_counts(dropna=False).head(8).to_dict(),
        "agreement_spec_vs_observed_pct": round(float(
            (ins.loc[ins["spec"].notna(), "spec"]
             == ins.loc[ins["spec"].notna(), "T_obs"]).mean() * 100), 3)}

    # -------------------------------------------------- no-information baseline
    tr = ins[ins["fold"] == 0]
    te = ins[ins["fold"] == 1]
    glob_mode = tr["T_obs"].mode()[0]
    out["baseline_no_information"] = {
        "mode_T": str(glob_mode),
        "acc_T_on_test": round(float((te["T_obs"] == glob_mode).mean()), 4),
        "acc_M_on_test_global_mode": None}
    gmode = tr["machine_id"].mode()[0]
    out["baseline_no_information"]["acc_M_on_test_global_mode"] = round(
        float((te["machine_id"] == gmode).mean()), 4)
    # same baseline but per card type, i.e. an adversary who knows the type
    msub = tr.groupby("T_obs")["machine_id"].agg(lambda s: s.mode()[0])
    pred = te["T_obs"].map(msub)
    out["baseline_no_information"]["acc_M_on_test_given_T"] = round(
        float((te["machine_id"] == pred).mean()), 4)
    sup_t = tr.groupby("T_obs")["machine_id"].nunique()
    w_t = te["T_obs"].value_counts(normalize=True)
    out["baseline_no_information"]["mean_log2_machines_within_type"] = round(
        float(sum(float(w_t.get(t, 0.0)) * np.log2(max(int(sup_t.get(t, 1)), 1))
                  for t in sup_t.index)), 4)

    # -------------------------------------------------- per-(A,T) exchange base
    a2 = a.assign(dur=(a["end"] - a["start"]).clip(lower=0))
    at = (a2.groupby(["A", "T_obs"], observed=True)
            .agg(placements=("machine_id", "size"),
                 mean_gpu=("gpu_pct", "mean"),
                 median_dur=("dur", "median"),
                 p90_dur=("dur", lambda s: float(s.quantile(.9))))
            .reset_index())
    at["share_within_A"] = (at["placements"]
                            / at["placements"].groupby(at["A"]).transform("sum"))
    reliable = at["placements"] >= 500
    best = at[reliable].groupby("A")["median_dur"].min()
    at["dur_penalty_vs_fastest_type"] = (at["median_dur"]
                                         / at["A"].map(best)).round(3)
    at["penalty_reliable"] = reliable
    at.to_csv(f"{C.SUPP}/algo_x_type.csv", index=False)
    log("algo_x_type.csv written")
    out["algo_x_type_top"] = at.sort_values("placements", ascending=False) \
        .head(12).to_dict("records")

    # ---- held-out predictability of the COARSE decision --------------------
    # same protocol as 03b, observable = card type: does knowing the group
    # (data proxy) or the user let an adversary name the type?
    ins["one"] = 1

    def heldout_mode(ycol, xcols, frame):
        f = frame.dropna(subset=xcols + [ycol])
        g = (f.groupby(xcols + ["fold", ycol], observed=True).size()
               .rename("n").reset_index())
        trn, tst = g[g["fold"] == 0], g[g["fold"] == 1]
        mode = trn.loc[trn.groupby(xcols, observed=True)["n"].idxmax(),
                       xcols + [ycol]].rename(columns={ycol: "m"})
        tt = tst.merge(mode, on=xcols, how="left")
        acc = float(tt.loc[tt[ycol].eq(tt["m"]), "n"].sum() / max(tt["n"].sum(), 1))
        label = trn.groupby(ycol)["n"].sum().idxmax()
        base = float(tst.loc[tst[ycol] == label, "n"].sum() / max(tst["n"].sum(), 1))
        return {"x": xcols, "cells": int(len(mode)),
                "test_placements": int(tt["n"].sum()),
                "modal_acc_heldout": round(acc, 4),
                "modal_acc_baseline": round(base, 4),
                "excess_log2": round(float(np.log2(max(acc, 1e-9))
                                           - np.log2(max(base, 1e-9))), 4)}

    out["coarse_heldout"] = {
        "T_from_nothing": heldout_mode("T_obs", ["one"], ins),
        "T_from_U": heldout_mode("T_obs", ["U"], ins),
        "T_from_D": heldout_mode("T_obs", ["D"], ins),
        "T_from_U_A": heldout_mode("T_obs", ["U", "A"], a),
        "M_from_D_T": heldout_mode("machine_id", ["D", "T_obs"], ins)}

    with open(f"{C.SUPP}/coarse.json", "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    log(json.dumps({k: v for k, v in out.items()
                    if k.startswith(("H_", "I(", "declared", "baseline"))},
                   indent=2, default=str))


if __name__ == "__main__":
    main()
