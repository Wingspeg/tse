#!/usr/bin/env python3
"""Step 02 -- placement-feasible set F_i and the degradation spectrum.

Four candidate constructions of F_i for every GPU task i, all computable from
the trace alone:

  n_F_type      machines of the card type the task ended up on.  Static and
                outcome-based -- this is the "capability" reading of F_i and is
                the construction that made the pilot report rho_B = 0.
  n_F_cap       machines whose TOTAL GPU count can hold the request.  Static,
                type-blind.
  n_F_dyn_gpu   machines of that type whose FREE GPU at the decision instant
                covers the request (concurrency-aware).
  n_F_dyn       as n_F_dyn_gpu but also free CPU and free memory must cover the
                request.  This is the headline F_i.
  n_F_dyn_notype n_F_dyn with the card-type constraint dropped (shows how much
                of the degeneracy is type partitioning vs contention).

Decision instant = job submission time (arrival) for the main run, and task
launch time (placement) for the sensitivity run.

rho_B = Pr[|F_dyn| = 1]  is the forced-decision rate (D5 / L2).
Pr[|F_dyn| = 0] together with obs_in_F_dyn_pct measures how well the
reconstruction explains the placement the trace actually recorded.

Occupancy reconstruction: usage(t) on machine m =
    sum_{instances on m, start<=t} req  -  sum_{..., end<=t} req
stored as per-machine sorted-start / sorted-end prefix sums, queried by
np.searchsorted.
"""
from __future__ import annotations

import json
import os
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

import common as C

GPU_TYPES = ["CPU", "MISC", "P100", "T4", "V100", "V100M32"]
G = {}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load():
    mc = pd.read_csv(f"{C.NORM}/machines.csv.gz")
    tk = pd.read_csv(f"{C.NORM}/tasks.csv.gz")
    ins = pd.read_csv(f"{C.NORM}/instances.csv.gz")
    mc = mc[mc["cap_gpu"] > 0].reset_index(drop=True)      # GPU-bearing only

    tk = tk[(tk["is_gpu"] == 1) & tk["arrival"].notna() & tk["placement"].notna()]
    tk = tk.reset_index(drop=True)
    log(f"GPU tasks with times = {len(tk):,} | GPU machines = {len(mc)} "
        f"| instances = {len(ins):,}")

    key = tk["job_name"].astype(str) + "|" + tk["task_name"].astype(str)
    gi = ins[(ins["is_gpu"] == 1) & ins["machine_id"].notna()].copy()
    gk = gi["job_name"].astype(str) + "|" + gi["task_name"].astype(str)
    tk_key = pd.Series(np.arange(len(tk)), index=key.values)
    idx = tk_key.reindex(gk.values).to_numpy("float64")
    good = ~np.isnan(idx)
    obs = np.full(len(tk), -1, "int32")
    tidx = idx[good].astype("int64")
    obs[tidx] = gi["machine_id"].to_numpy("int32")[good]      # last wins: fine
    nmach = pd.Series(gi["machine_id"].to_numpy("int32")[good]).groupby(tidx).nunique()
    multi = np.zeros(len(tk), "int32")
    multi[nmach.index.to_numpy()] = (nmach.to_numpy() > 1).astype("int32")

    G.update(dict(
        tk=tk, n=len(tk),
        t_arr=tk["arrival"].to_numpy("float64"),
        t_plc=tk["placement"].to_numpy("float64"),
        req_gpu=(tk["plan_gpu"].fillna(0).to_numpy("float64")) / 100.0,
        req_cpu=(tk["plan_cpu"].fillna(0).to_numpy("float64")) / 100.0,
        req_mem=tk["plan_mem"].fillna(0).to_numpy("float64"),
        t_type=tk["gpu_type_id"].to_numpy("int16"),
        obs=obs, multi=multi,
        m_id=mc["machine_id"].to_numpy("int32"),
        m_gpu=mc["cap_gpu"].to_numpy("float64"),
        m_cpu=mc["cap_cpu"].to_numpy("float64"),
        m_mem=mc["cap_mem"].to_numpy("float64"),
        m_type=mc["gpu_type_id"].to_numpy("int16"),
    ))

    mid = ins["machine_id"].to_numpy("int32")
    keep = pd.Series(mid).isin(pd.Series(mc["machine_id"])).to_numpy()
    ins_k = ins[keep]
    mid_k = ins_k["machine_id"].to_numpy("int32")
    st_k = ins_k["start"].to_numpy("float64")
    en_k = ins_k["end"].to_numpy("float64")
    vals = {"gpu": ins_k["gpu_pct"].to_numpy("float64") / 100.0,
            "cpu": ins_k["cpu_pct"].to_numpy("float64") / 100.0,
            "mem": ins_k["mem_gb"].to_numpy("float64")}
    mid_map = {m: i for i, m in enumerate(mc["machine_id"].to_numpy("int32"))}
    lut = np.full(int(ins["machine_id"].max()) + 2, -1, "int32")
    lut[mc["machine_id"].to_numpy("int32")] = np.arange(len(mc), dtype="int32")
    compact = lut[mid_k]
    good = compact >= 0
    mid_k, st_k, en_k = mid_k[good], st_k[good], en_k[good]
    compact = compact[good]
    vals = {k: v[good] for k, v in vals.items()}

    M = len(mc)
    counts = np.bincount(compact, minlength=M)
    bo = np.zeros(M + 1, dtype="int64")
    bo[1:] = np.cumsum(counts + 1)          # each block gets a leading zero
    total = int(bo[-1])
    buf = {}
    for res in ("gpu", "cpu", "mem"):
        buf[res] = {k: np.zeros(total) for k in
                    ("s_start", "s_cum", "e_start", "e_cum")}
    order = np.argsort(compact, kind="stable")
    seg = 0
    for m in range(M):
        ln = int(counts[m])
        ix = order[seg:seg + ln]
        seg += ln
        b = int(bo[m])
        s, e = st_k[ix], en_k[ix]
        o1, o2 = np.argsort(s, kind="stable"), np.argsort(e, kind="stable")
        for res in ("gpu", "cpu", "mem"):
            v = vals[res][ix]
            B = buf[res]
            B["s_start"][b:b + ln] = s[o1]
            B["e_start"][b:b + ln] = e[o2]
            B["s_cum"][b + 1:b + 1 + ln] = np.cumsum(v[o1])
            B["e_cum"][b + 1:b + 1 + ln] = np.cumsum(v[o2])
    G.update(dict(buf=buf, bo=bo, counts=counts, M=M))
    log(f"occupancy index built over {int(counts.sum()):,} instance records")


def used(m, res, t):
    b, ln = int(G["bo"][m]), int(G["counts"][m])
    if ln == 0:
        return np.zeros(len(t))
    B = G["buf"][res]
    k1 = np.searchsorted(B["s_start"][b:b + ln], t, side="right")
    k2 = np.searchsorted(B["e_start"][b:b + ln], t, side="right")
    return B["s_cum"][b + k1] - B["e_cum"][b + k2]


def scan(lo, hi, tvec):
    """|F| counts for tasks [lo,hi) when the scheduler decides at times tvec."""
    n = hi - lo
    rg = G["req_gpu"][lo:hi]
    rc = G["req_cpu"][lo:hi]
    rm = G["req_mem"][lo:hi]
    typ = G["t_type"][lo:hi]
    obs = G["obs"][lo:hi]
    f_g = np.zeros(n, "int32")
    f_a = np.zeros(n, "int32")
    f_n = np.zeros(n, "int32")
    hit = np.zeros(n, "int32")
    for m in range(G["M"]):
        cap_g, cap_c, cap_m = G["m_gpu"][m], G["m_cpu"][m], G["m_mem"][m]
        if cap_g < rg.min():
            continue
        ok_g = (cap_g - used(m, "gpu", tvec)) >= rg
        if not ok_g.any():
            continue
        same = ok_g & ((typ == G["m_type"][m]) | (typ < 0))
        f_g[same] += 1
        ok_a = ok_g & ((cap_c - used(m, "cpu", tvec)) >= rc)
        if ok_a.any():
            ok_a &= (cap_m - used(m, "mem", tvec)) >= rm
            f_n[ok_a] += 1
            f_a[ok_a & ((typ == G["m_type"][m]) | (typ < 0))] += 1
        hit[same & (obs == G["m_id"][m])] = 1
    return f_g, f_a, f_n, hit


def _job(args):
    lo, hi, which = args
    t = G["t_arr"][lo:hi] if which == "arr" else G["t_plc"][lo:hi]
    return (lo, hi) + scan(lo, hi, t)


def main():
    paths = {w: f"{C.FEAS}/task_feasible_{w}.csv.gz" for w in ("arr", "plc")}
    reuse = os.environ.get("REUSE") == "1" and all(
        os.path.exists(p) for p in paths.values())
    if reuse:
        log("REUSE=1 -> report only, no scan")
    else:
        scan_all()
    report(paths)


def scan_all():
    log("loading")
    load()
    n = G["n"]
    rg = G["req_gpu"]
    typ = G["t_type"]
    m_type = G["m_type"]
    m_gpu = G["m_gpu"]

    # static spectra -------------------------------------------------------
    f_type = np.zeros(n, "int32")
    for code in range(-1, len(GPU_TYPES)):
        if code < 0:
            tsel = np.where(typ < 0)[0]
            nsel = np.where(m_type >= 0)[0]
        else:
            tsel = np.where(typ == code)[0]
            nsel = np.where(m_type == code)[0]
        if len(tsel):
            f_type[tsel] = len(nsel)
    caps = np.sort(m_gpu)
    f_cap = (len(caps) - np.searchsorted(caps, rg, side="left")).astype("int32")

    nproc = 24
    edges = np.linspace(0, n, min(nproc, max(1, n // 2000)) + 1).astype("int64")
    for which in ("arr", "plc"):
        chunks = [(int(edges[i]), int(edges[i + 1]), which) for i in range(len(edges) - 1)]
        cache = f"{C.FEAS}/task_feasible_{which}.csv.gz"
        f_g = np.zeros(n, "int32")
        f_a = np.zeros(n, "int32")
        f_n = np.zeros(n, "int32")
        hit = np.zeros(n, "int32")
        log(f"dynamic scan @ {which} on {len(chunks)} procs")
        # On macOS/Python 3.13, spawned workers do not inherit the large
        # global occupancy state. Keep a deterministic serial fallback for
        # local verification; the Linux/server multiprocessing path may use
        # an initializer in a separate revision.
        for args in chunks:
            lo, hi, _which = args
            t = G["t_arr"][lo:hi] if which == "arr" else G["t_plc"][lo:hi]
            a, b, c, d = scan(lo, hi, t)
            f_g[lo:hi], f_a[lo:hi], f_n[lo:hi], hit[lo:hi] = a, b, c, d
            log(f"  {lo:,}-{hi:,} ok")
        pd.DataFrame({
            "task_id": G["tk"]["task_id"], "job_id": G["tk"]["job_id"],
            "decision_time": G["t_arr"] if which == "arr" else G["t_plc"],
            "gpu_type": typ, "req_gpu": rg, "req_cpu": G["req_cpu"],
            "req_mem": G["req_mem"],
            "n_F_type": f_type, "n_F_cap": f_cap,
            "n_F_dyn_gpu": f_g, "n_F_dyn": f_a, "n_F_dyn_notype": f_n,
            "obs_in_F": hit, "obs_machine": G["obs"], "multi_machine": G["multi"],
        }).to_csv(cache, index=False)

def prof(v):
    v = v.to_numpy("float64") if hasattr(v, "to_numpy") else np.asarray(v, "float64")
    return {"mean": round(float(v.mean()), 2),
            "p01": round(float(np.quantile(v, .01)), 1),
            "median": round(float(np.median(v)), 1),
            "p90": round(float(np.quantile(v, .90)), 1),
            "p99": round(float(np.quantile(v, .99)), 1),
            "max": float(v.max()),
            "zero_pct": round(float((v == 0).mean() * 100), 4),
            "one_pct": round(float((v == 1).mean() * 100), 4),
            "le4_pct": round(float((v <= 4).mean() * 100), 4),
            "le16_pct": round(float((v <= 16).mean() * 100), 4)}


def report(paths):
    mc = pd.read_csv(f"{C.NORM}/machines.csv.gz")
    res = {"n_gpu_machines": int((mc["cap_gpu"] > 0).sum()),
           "gpu_cards_total": float(mc.loc[mc["cap_gpu"] > 0, "cap_gpu"].sum())}
    dfs = {}
    for which, p in paths.items():
        d = pd.read_csv(p)
        dfs[which] = d
        res[f"decision_{which}"] = {
            "n": int(len(d)),
            "n_F_type": prof(d["n_F_type"]), "n_F_cap": prof(d["n_F_cap"]),
            "n_F_dyn_gpu": prof(d["n_F_dyn_gpu"]), "n_F_dyn": prof(d["n_F_dyn"]),
            "n_F_dyn_notype": prof(d["n_F_dyn_notype"]),
            "obs_in_F_pct": round(float(d["obs_in_F"].mean() * 100), 3)}
    res["n_gpu_tasks"] = int(len(dfs["arr"]))

    df = dfs["plc"]
    df["req_bucket"] = pd.cut(df["req_gpu"], [-0.001, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0],
                              labels=["<=0.25", "<=0.5", "<=1", "<=2", "<=4", "<=8"])
    df["type_name"] = df["gpu_type"].map({i: t for i, t in enumerate(GPU_TYPES)})\
        .fillna("unspecified")
    df["arr_decile"] = pd.qcut(df["decision_time"], 10, labels=False, duplicates="drop")
    df["is1"] = (df["n_F_dyn"] == 1).astype(float)
    df["is0"] = (df["n_F_dyn"] == 0).astype(float)
    df["le4"] = (df["n_F_dyn"] <= 4).astype(float)
    df["le16"] = (df["n_F_dyn"] <= 16).astype(float)
    df["obs"] = df["obs_in_F"].astype(float)
    strata = {}
    for dim in ("type_name", "req_bucket", "arr_decile"):
        g = df.groupby(dim, observed=True)
        t = pd.DataFrame({"n": g.size(), "mean": g["n_F_dyn"].mean(),
                          "median": g["n_F_dyn"].median(),
                          "p05": g["n_F_dyn"].quantile(.05),
                          "rho_B_pct": g["is1"].mean() * 100,
                          "zero_pct": g["is0"].mean() * 100,
                          "le4_pct": g["le4"].mean() * 100,
                          "le16_pct": g["le16"].mean() * 100,
                          "obs_in_F_pct": g["obs"].mean() * 100})
        t.round(3).to_csv(f"{C.FEAS}/strata_{dim}.csv")
        strata[dim] = t.round(3).to_dict("index")
    res["strata_plc"] = strata
    res["multi_machine_task_pct"] = round(float((df["multi_machine"] > 0).mean() * 100), 3)
    df[df["n_F_dyn"] <= 8].to_csv(f"{C.FEAS}/small_F.csv.gz", index=False)
    # empirical pmf of |F_dyn| (the degradation spectrum proper)
    vc = df["n_F_dyn"].value_counts().sort_index()
    pmf = pd.DataFrame({"n_F": vc.index, "freq": vc.to_numpy() / len(df)})
    pmf.to_csv(f"{C.FEAS}/pmf_abs_F.csv", index=False)
    res["pmf_head"] = {int(k): round(float(v * 100), 4)
                       for k, v in list(pmf.set_index("n_F")["freq"].items())[:20]}
    with open(f"{C.FEAS}/spectrum.json", "w") as fh:
        json.dump(res, fh, indent=2, default=str)
    log(json.dumps({k: v for k, v in res.items()
                    if k not in ("strata_plc",)}, indent=2, default=str))


if __name__ == "__main__":
    main()
