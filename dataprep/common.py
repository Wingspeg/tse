#!/usr/bin/env python3
"""Shared paths / schema for the security-paper data prep (Alibaba PAI GPU v2020).

Column semantics follow the official trace README (fetched to
datasets/alibaba-cluster-trace-gpu-v2020/README.md).  The raw CSVs have NO
header row, so names are assigned positionally.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # repository root
RAW = Path(os.environ.get(
    "TRACE_RAW",
    ROOT / "data" / "alibaba-cluster-trace-gpu-v2020" / "raw",
))
OUT = Path(os.environ.get("SEC_OUT", ROOT / "dataprep" / "local_out"))

NORM = os.path.join(OUT, "norm")
FEAS = os.path.join(OUT, "feas")
SUPP = os.path.join(OUT, "support")
REP = os.path.join(OUT, "reports")
for _d in (NORM, FEAS, SUPP, REP):
    os.makedirs(_d, exist_ok=True)

# --- schemas (0-indexed positional names, verbatim from README) -------------
JOB_COLS = ["job_name", "job_uid", "user", "status", "start_time", "end_time"]

TASK_COLS = [
    "job_name", "task_name", "inst_num", "status", "start_time", "end_time",
    "plan_cpu", "plan_mem", "plan_gpu", "gpu_type",
]

INSTANCE_COLS = [
    "job_name", "task_name", "inst_name", "worker_name", "job_uid", "status",
    "start_time", "end_time", "machine",
]

GROUP_TAG_COLS = [
    "job_uid", "user", "gpu_type_spec", "group", "workload",
]

MACHINE_COLS = ["machine", "gpu_type", "cap_cpu", "cap_mem", "cap_gpu"]

# machine_spec is tiny and does have no header either.

TIME_SPAN_NOTE = "seconds since an arbitrary epoch (desensitised)"


def u(path: str) -> str:
    """unix-style join, kept for symmetry/logging."""
    return os.path.abspath(path)
