#!/usr/bin/env python3
"""Step 03b -- sample-size-safe leakage of the placement channel.

Step 03's plug-in conditional entropies are not trustworthy for fine-grained
conditioning variables: the `group` tag has 279,701 values over 4.6M
placements, the median stratum holds a single placement, so H(M|group) is
pushed toward 0 and I(M;D|U)=2.94 bits is memorisation, not measurement.
This step replaces those with estimators that stay honest under finite
samples.  Every placement is split 50/50 by a deterministic hash; TRAIN is
used to fit, TEST only to score.

  (1) saturation table -- observed support |S(x)| as a function of the number
      of placements n(x).  If degeneracy were a pure sample artefact the curve
      rises with n; real structure shows a flat spot at small |S|.
  (2) held-out modal accuracy -- the machine most often used by stratum x on
      TRAIN, scored on TEST.  That is the success probability of an adversary
      who knows x (and the cluster's habits) but not the schedule.  Leakage
      proxy follows the evaluation draft's convention 2*acc - 1.
  (3) held-out MI -- I(M;X|C) = H(M|C) - H(M|C,X) with H(M|C) Miller-Madow
      corrected on TRAIN and H(M|C,X) a held-out cross-entropy.  The two
      biases point in opposite directions to step 03, so the number is a
      conservative reading of the channel.

Hidden hypotheses x:  U (user) | U x A (user, algorithm tag) | D (group, data
proxy) | D x T (data, compute) | R (request size, sanity control).
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

import common as C

BUCKETS = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 4096, 1e12]
LBL = [f"{a}-{int(b)-1}" if b < 1e12 else f">={int(a)}"
       for a, b in zip(BUCKETS[:-1], BUCKETS[1:])]
LOG2 = np.log(2.0)


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def build():
    mc = pd.read_csv(f"{C.NORM}/machines.csv.gz").set_index("machine_id")
    jb = pd.read_csv(f"{C.NORM}/jobs.csv.gz")[["job_name", "job_uid", "user"]]
    tk = pd.read_csv(f"{C.NORM}/tasks.csv.gz")
    ins = pd.read_csv(f"{C.NORM}/instances.csv.gz")
    tg = pd.read_csv(f"{C.NORM}/tags.csv.gz")

    ins = ins[ins["is_gpu"] == 1].copy()
    ins["M"] = ins["machine_id"].astype("int32")
    ins["T"] = ins["M"].map(mc["gpu_type"])
    tkey = tk.drop_duplicates(["job_name", "task_name"], keep="first")[
        ["job_name", "task_name", "gpu_type"]]
    ins = ins.merge(tkey, on=["job_name", "task_name"], how="left")
    ins = ins.merge(jb.drop_duplicates("job_name"), on="job_name", how="left")
    ins = ins.merge(tg[["job_uid", "group", "workload"]].drop_duplicates("job_uid"),
                    on="job_uid", how="left")
    ins["U"] = ins["user"].fillna("__na__")
    ins["A"] = ins["workload"].replace("", np.nan)
    ins["D"] = ins["group"].replace("", np.nan)
    ins["R"] = pd.cut(ins["gpu_pct"], [-0.001, 25, 50, 100, 200, 400, 800],
                      labels=["<=0.25", "<=0.5", "<=1", "<=2", "<=4", "<=8"])
    ins["fold"] = (pd.util.hash_pandas_object(
        ins["job_name"].astype(str) + "|" + ins["task_name"].astype(str) + "|"
        + ins["M"].astype(str), index=False) % 2).astype("int8")
    return ins.dropna(subset=["M", "T"])


def strat_stats(df, xcols, name, out):
    d = df.dropna(subset=xcols + ["M"])
    g = (d.groupby(xcols + ["fold", "M"], observed=True).size()
           .rename("n").reset_index())
    tr, te = g[g["fold"] == 0], g[g["fold"] == 1]
    best = tr.loc[tr.groupby(xcols, observed=True)["n"].idxmax(),
                  xcols + ["M"]].rename(columns={"M": "modal"})
    tem = te.merge(best, on=xcols, how="left")
    tem["hit"] = np.where(tem["M"].eq(tem["modal"]), tem["n"], 0)
    agg = pd.DataFrame({
        "n_tr": tr.groupby(xcols, observed=True)["n"].sum(),
        "k_tr": tr.groupby(xcols, observed=True).size(),
        "n_te": te.groupby(xcols, observed=True)["n"].sum(),
        "k_te": te.groupby(xcols, observed=True).size(),
        "hits": tem.groupby(xcols, observed=True)["hit"].sum()}).fillna(0)
    agg["bucket"] = pd.cut(agg["n_tr"] + agg["n_te"], BUCKETS, labels=LBL,
                           right=False)
    agg["acc_stratum"] = agg["hits"] / agg["n_te"].clip(lower=1)
    gg = agg.groupby("bucket", observed=True)
    tab = pd.DataFrame({
        "strata": gg.size(),
        "placements": gg["n_tr"].sum() + gg["n_te"].sum(),
        "mean_n_te": gg["n_te"].mean(),
        "median_support_te": gg["k_te"].median(),
        "mean_support_te": gg["k_te"].mean(),
        "frac_support_te_eq_1": gg["k_te"].apply(lambda s: float((s == 1).mean())),
        "modal_acc_pooled": gg["hits"].sum() / gg["n_te"].sum(),
        "modal_acc_macro": gg["acc_stratum"].mean(),
    }).round(4)
    tab.to_csv(f"{C.SUPP}/saturation_{name}.csv")
    tot = agg["n_te"].sum()
    out[name] = {
        "strata": int(len(agg)), "test_placements": int(tot),
        "modal_acc_pooled": round(float(agg["hits"].sum() / tot), 4),
        "leakage_2acc_minus_1": round(float(max(2 * agg["hits"].sum() / tot - 1, 0)), 4),
        "frac_support_te_eq_1": round(float((agg["k_te"] == 1).mean()), 4),
        "by_size": tab.to_dict("index")}
    log(f"  {name:6s} strata={out[name]['strata']:>8,} "
        f"acc={out[name]['modal_acc_pooled']:.3f} "
        f"leak={out[name]['leakage_2acc_minus_1']:.3f} "
        f"P(S_te=1)={out[name]['frac_support_te_eq_1']:.3f}")
    return agg


def heldout_mi(d, cond_cols, xcol):
    d = d.dropna(subset=cond_cols + [xcol])
    cl = cond_cols + [xcol]
    kx, km = len(cond_cols), len(cl)            # level of X = kx, level of M = kx+1
    g = (d.groupby(cl + ["M", "fold"], observed=True).size()
           .rename("n").reset_index())
    tr = g[g["fold"] == 0].set_index(cl + ["M"])["n"]
    te = g[g["fold"] == 1].set_index(cl + ["M"])["n"]

    # ---- H(M|C) on train, Miller-Madow corrected ---------------------------
    lm = list(range(kx)) + [kx + 1]
    n_cm = tr.groupby(level=lm).sum()
    n_c = n_cm.groupby(level=list(range(kx))).sum()
    p_cm = n_cm / n_c
    ent_c = -(p_cm * np.log2(p_cm)).groupby(level=list(range(kx))).sum()
    k_c = n_cm.groupby(level=list(range(kx))).size()
    bias_c = (k_c - 1) / (2.0 * n_c * LOG2)
    w_c = n_c / n_c.sum()
    h_m_given_c = float((w_c * (ent_c - bias_c)).sum())

    # ---- held-out CE of M given (C,X) --------------------------------------
    p_tr = tr / tr.groupby(level=list(range(kx + 1))).transform("sum")
    j = pd.concat([p_tr.rename("p"), te.rename("n_te")], axis=1, join="inner")
    w_cell = j.groupby(level=list(range(kx + 1)))["n_te"].sum()
    ce_cell = ((-np.log2(j["p"].clip(lower=1e-12)) * j["n_te"])
               .groupby(level=list(range(kx + 1))).sum() / w_cell)
    h_m_given_cx = float(((w_cell / w_cell.sum()) * ce_cell).sum())
    cover = float(w_cell.sum() / max(te.sum(), 1))
    return {"H_M_given_C_bits": round(h_m_given_c, 4),
            "heldout_CE_M_given_CX_bits": round(h_m_given_cx, 4),
            "I_lower_bound_bits": round(max(h_m_given_c - h_m_given_cx, 0.0), 4),
            "test_coverage_of_train_support": round(cover, 4),
            "n_train": int(tr.sum()), "n_test": int(te.sum())}


def main():
    log("loading")
    ins = build()
    log(f"GPU placements {len(ins):,}; folds "
        f"{ins['fold'].value_counts().sort_index().to_dict()}")
    out = {"n_placements": int(len(ins)),
           "n_machines": int(ins["M"].nunique())}
    log("saturation + held-out modal accuracy")
    strat_stats(ins[["U", "M", "fold"]], ["U"], "U", out)
    strat_stats(ins[["U", "A", "M", "fold"]].dropna(subset=["A"]), ["U", "A"], "UA", out)
    strat_stats(ins[["D", "M", "fold"]].dropna(subset=["D"]), ["D"], "D", out)
    strat_stats(ins[["D", "T", "M", "fold"]].dropna(subset=["D"]), ["D", "T"], "DT", out)
    strat_stats(ins[["R", "M", "fold"]].dropna(subset=["R"]), ["R"], "R", out)

    log("held-out mutual information")
    out["heldout_mi"] = {}
    for nm, d, cond, x in [
        ("I(M;A|U)", ins, ["U"], "A"),
        ("I(M;D|U)", ins, ["U"], "D"),
        ("I(M;T|U)", ins, ["U"], "T"),
        ("I(M;R|U)", ins, ["U"], "R"),
        ("I(M;A|U,T)", ins, ["U", "T"], "A"),
    ]:
        try:
            out["heldout_mi"][nm] = heldout_mi(d, cond, x)
            log(f"  {nm:14s} {out['heldout_mi'][nm]}")
        except Exception as exc:
            out["heldout_mi"][nm] = {"error": repr(exc)}
            log(f"  {nm} FAILED {exc!r}")

    with open(f"{C.SUPP}/heldout.json", "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    log("heldout.json written")


if __name__ == "__main__":
    main()
