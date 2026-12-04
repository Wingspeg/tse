#!/usr/bin/env python3
"""Step 01 -- normalise the raw PAI GPU v2020 CSVs into slim indexed tables.

Writes to $SEC_OUT/norm:
  machines.csv.gz     machine_id, machine, gpu_type, gpu_type_id, cap_gpu, cap_cpu, cap_mem
  jobs.csv.gz         job_id, job_name, job_uid, user, status, start_time, end_time
  tasks.csv.gz        task_id, job_id, job_name, task_name, arrival, placement, delay,
                      inst_num, status, plan_gpu, plan_cpu, plan_mem, gpu_type,
                      gpu_type_id, is_gpu
  instances.csv.gz    job_name, task_name, machine_id, start, end, gpu_pct,
                      cpu_pct, mem_gb, is_gpu
  tags.csv.gz         job_id, user, gpu_type_spec, group, workload
  quality.json        row counts / join hit rates / field missingness
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

import common as C

GPU_TYPES = ["CPU", "MISC", "P100", "T4", "V100", "V100M32"]
TYPE_ID = {t: i for i, t in enumerate(GPU_TYPES)}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def read_raw(name, cols, usecols=None):
    path = f"{C.RAW}/{name}.csv"
    df = pd.read_csv(path, header=None, names=cols, usecols=usecols,
                     dtype=str, keep_default_na=False, na_filter=False)
    log(f"  read {name}: {len(df):,} rows")
    return df


def num(s):
    return pd.to_numeric(s.replace("", np.nan), errors="coerce").astype("float32")


def main():
    rep = {"schema_note": "columns per official README; raw CSVs are headerless"}

    # ---------------------------------------------------------------- machines
    log("machines")
    mc = read_raw("pai_machine_spec", C.MACHINE_COLS)
    mc = mc[mc["machine"].str.len() > 0].copy()
    mc["cap_gpu"] = num(mc["cap_gpu"])
    mc["cap_cpu"] = num(mc["cap_cpu"])
    mc["cap_mem"] = num(mc["cap_mem"])
    unknown = sorted(set(mc["gpu_type"]) - set(GPU_TYPES))
    mc["gpu_type_id"] = mc["gpu_type"].map(TYPE_ID).fillna(-1).astype("int8")
    mc.insert(0, "machine_id", np.arange(len(mc), dtype="int32"))
    mc_id = dict(zip(mc["machine"], mc["machine_id"]))
    mc[["machine_id", "machine", "gpu_type", "gpu_type_id",
        "cap_gpu", "cap_cpu", "cap_mem"]].to_csv(
        f"{C.NORM}/machines.csv.gz", index=False)
    rep["machines"] = {
        "rows": int(len(mc)),
        "by_gpu_type": mc["gpu_type"].value_counts().to_dict(),
        "cap_gpu_sum": float(mc["cap_gpu"].sum()),
        "cap_gpu_by_type": mc.groupby("gpu_type")["cap_gpu"].sum().to_dict(),
        "unknown_gpu_types": unknown,
    }
    log(f"  {len(mc)} machines, GPU cards total "
        f"{mc['cap_gpu'].sum():.0f}, unknown types={unknown}")

    # --------------------------------------------------------------------- jobs
    log("jobs")
    jb = read_raw("pai_job_table", C.JOB_COLS)
    jb = jb[jb["job_name"].str.len() > 0].copy()
    jb["start_time"] = num(jb["start_time"])
    jb["end_time"] = num(jb["end_time"])
    jb = jb.sort_values("job_name").drop_duplicates("job_name", keep="first")
    jb = jb.reset_index(drop=True)
    jb["job_id"] = np.arange(len(jb), dtype="int64")
    jb_id = dict(zip(jb["job_name"], jb["job_id"]))
    jb[["job_id", "job_name", "job_uid", "user", "status",
        "start_time", "end_time"]].to_csv(f"{C.NORM}/jobs.csv.gz", index=False)
    rep["jobs"] = {
        "rows": int(len(jb)),
        "unique_job_names": int(jb["job_name"].nunique()),
        "unique_users": int(jb["user"].nunique()),
        "status": jb["status"].value_counts().to_dict(),
        "end_time_missing_pct": float(jb["end_time"].isna().mean() * 100),
        "start_time_min": float(np.nanmin(jb["start_time"])),
        "start_time_max": float(np.nanmax(jb["start_time"])),
    }
    log(f"  {len(jb):,} jobs, users={jb['user'].nunique():,}")

    # -------------------------------------------------------------------- tasks
    log("tasks")
    tk = read_raw("pai_task_table", C.TASK_COLS)
    tk = tk[tk["job_name"].str.len() > 0].copy()
    for c in ("inst_num", "start_time", "end_time", "plan_cpu",
              "plan_mem", "plan_gpu"):
        tk[c] = num(tk[c])
    tk["gpu_type"] = tk["gpu_type"].fillna("")
    tk["gpu_type_id"] = tk["gpu_type"].map(TYPE_ID).fillna(-1).astype("int8")
    n_task = len(tk)
    tk["is_gpu"] = ((tk["plan_gpu"] > 0) & (tk["gpu_type"] != "")).astype("int8")
    # arrival = job submission; placement = task launch; delay = queueing
    tk["job_id"] = tk["job_name"].map(jb_id).fillna(-1).astype("int64")
    tk = tk.sort_values(["job_id", "task_name"]).reset_index(drop=True)
    tk.insert(0, "task_id", np.arange(len(tk), dtype="int64"))
    arr = jb.set_index("job_id")["start_time"]
    tk["arrival"] = tk["job_id"].map(arr)
    tk["placement"] = tk["start_time"]
    tk["delay"] = tk["placement"] - tk["arrival"]

    jobs_hit = float((tk["job_id"] >= 0).mean() * 100)
    bad_delay = float(((tk["delay"] < 0) | (tk["delay"] > 86400 * 7)).mean() * 100)
    sel = tk[tk["is_gpu"] == 1]
    keep = ["task_id", "job_id", "job_name", "task_name", "arrival", "placement",
            "delay", "inst_num", "status", "plan_gpu", "plan_cpu", "plan_mem",
            "gpu_type", "gpu_type_id", "is_gpu"]
    tk[keep].to_csv(f"{C.NORM}/tasks.csv.gz", index=False)
    rep["tasks"] = {
        "rows": int(n_task),
        "joined_to_job_pct": round(jobs_hit, 3),
        "is_gpu_rows": int(len(sel)),
        "gpu_task_pct": round(len(sel) / n_task * 100, 3),
        "gpu_no_type_rows": int(((tk["plan_gpu"] > 0) & (tk["gpu_type"] == "")).sum()),
        "gpu_type_dist": sel["gpu_type"].value_counts().to_dict(),
        "plan_gpu_quantiles": {str(q): float(np.nanquantile(sel["plan_gpu"], q))
                               for q in (0.0, .25, .5, .75, .9, .99, 1.0)},
        "plan_gpu_frac_le1": float((sel["plan_gpu"] <= 100).mean()),
        "whole_card": {str(int(g)): int((sel["plan_gpu"] == g).sum())
                       for g in (100, 200, 400, 800)},
        "inst_num_dist": sel["inst_num"].value_counts().head(8).to_dict(),
        "delay_pct_negative_or_huge": round(bad_delay, 3),
        "delay_quantiles_s": {str(q): float(np.nanquantile(sel["delay"].clip(lower=0), q))
                             for q in (.5, .9, .99)},
    }
    log(f"  {len(sel):,} GPU tasks of {n_task:,} "
        f"({len(sel)/n_task*100:.1f}%); job-join {jobs_hit:.2f}%")

    # ---------------------------------------------------------------- instances
    log("instances (2 GB)")
    ins = read_raw("pai_instance_table", C.INSTANCE_COLS,
                   usecols=["job_name", "task_name", "job_uid", "start_time",
                            "end_time", "machine"])
    ins = ins[ins["machine"].str.len() > 0].copy()
    ins["start"] = num(ins["start_time"])
    ins["end"] = num(ins["end_time"])
    del ins["start_time"], ins["end_time"]
    n_ins = len(ins)
    # per-instance resource demand == the parent task plan (README: inherited)
    tkmap = tk[["job_name", "task_name", "plan_gpu", "plan_cpu", "plan_mem", "is_gpu"]]
    tkmap = tkmap.drop_duplicates(["job_name", "task_name"], keep="first")
    ins = ins.merge(tkmap, on=["job_name", "task_name"], how="left")
    matched = ins["plan_gpu"].notna()
    log(f"  task-join matched {matched.mean()*100:.2f}% of {n_ins:,}")
    ins["machine_id"] = ins["machine"].map(mc_id)
    ok = matched & ins["machine_id"].notna() & ins["start"].notna()
    out = ins[ok].copy()
    out["machine_id"] = out["machine_id"].astype("int32")
    out["is_gpu"] = out["is_gpu"].fillna(0).astype("int8")
    out["gpu_pct"] = out["plan_gpu"].fillna(0.0)
    out["cpu_pct"] = out["plan_cpu"].fillna(0.0)
    out["mem_gb"] = out["plan_mem"].fillna(0.0)
    bad_span = float((out["end"] <= out["start"]).mean() * 100)
    out["end"] = out["end"].where(out["end"] > out["start"], out["start"] + 1.0)
    cols = ["job_name", "task_name", "machine_id", "start", "end",
            "gpu_pct", "cpu_pct", "mem_gb", "is_gpu"]
    out[cols].to_csv(f"{C.NORM}/instances.csv.gz", index=False)
    rep["instances"] = {
        "rows": int(n_ins),
        "usable_rows": int(len(out)),
        "task_join_pct": round(float(matched.mean() * 100), 3),
        "machine_join_pct": round(float(ins["machine"].map(mc_id).notna().mean() * 100), 3),
        "gpu_instances": int(out["is_gpu"].sum()),
        "nonpositive_span_pct": round(bad_span, 4),
        "start_min": float(out["start"].min()),
        "end_max": float(out["end"].max()),
        "duration_quantiles_s": {str(q): float(np.nanquantile(out["end"] - out["start"], q))
                                 for q in (.5, .9, .99)},
    }
    log(f"  usable {len(out):,} ({out['is_gpu'].sum():,} GPU)")

    # --------------------------------------------------------------------- tags
    log("group_tag")
    gt = read_raw("pai_group_tag_table", C.GROUP_TAG_COLS)
    gt = gt[gt["job_uid"].str.len() > 0].copy()
    gt = gt.drop_duplicates("job_uid", keep="first")
    gt.to_csv(f"{C.NORM}/tags.csv.gz", index=False)
    rep["group_tag"] = {
        "rows": int(len(gt)),
        "unique_users": int(gt["user"].nunique()),
        "gpu_type_spec_nonempty": int((gt["gpu_type_spec"] != "").sum()),
        "gpu_type_spec_values": gt.loc[gt["gpu_type_spec"] != "",
                                       "gpu_type_spec"].value_counts().to_dict(),
        "group_nonempty": int((gt["group"] != "").sum()),
        "group_unique": int(gt.loc[gt["group"] != "", "group"].nunique()),
        "workload_nonempty": int((gt["workload"] != "").sum()),
        "workload_values": gt.loc[gt["workload"] != "", "workload"]
                            .value_counts().to_dict(),
    }
    log(f"  {len(gt):,} tagged job_ids; gpu_type_spec non-empty "
        f"{rep['group_tag']['gpu_type_spec_nonempty']:,}")

    # ------------------------------------------------------------ cross checks
    log("cross-table key graph")
    gpu_inst = out[out["is_gpu"] == 1]
    rep["linkage"] = {
        "gpu_instance_tag_join_pct": round(
            float(gpu_inst["job_name"].isin(set(jb_id)).mean() * 100), 3),
        "distinct_machines_seen_by_gpu": int(gpu_inst["machine_id"].nunique()),
        "gpu_demand_total_card_s": float((gpu_inst["gpu_pct"] / 100.0
                                          * (gpu_inst["end"] - gpu_inst["start"])).sum()),
    }
    # machine utilisation baseline: requested card-seconds vs capacity card-seconds
    cap_cs = float((mc["cap_gpu"] * (rep["instances"]["end_max"]
                                     - rep["instances"]["start_min"])).sum())
    rep["linkage"]["cluster_gpu_demand_packing_rate"] = round(
        rep["linkage"]["gpu_demand_total_card_s"] / cap_cs, 4)

    with open(f"{C.REP}/quality.json", "w") as fh:
        json.dump(rep, fh, indent=2, ensure_ascii=False, default=str)
    log("quality.json written")
    print(json.dumps(rep, indent=2, default=str)[:3000], flush=True)


if __name__ == "__main__":
    main()
