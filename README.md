# Artifact: Non-Decomposable Ternary Authorization for Privacy-Preserving Computation

This repository is the artifact for the paper

> Liying Wang. *Non-Decomposable Ternary Authorization for Privacy-Preserving
> Computation: Gap Detection and an Attainable Placement-Leakage Floor.*
> Manuscript under review (Elsevier), 2026.

It contains the deterministic rebuild pipeline for the A/C/D tables and the
governance labels, the implementation of the four mechanisms (JTA, JA-BPRP,
TCEB, ERDB), the experiment harness behind every measured table in the
evaluation section, the result files from which each reported number is read,
and a manifest that maps every number to the file it comes from.

The trace-level raw data and the derived tables are **not** stored here (size
and redistribution terms); everything below is regenerated from the public
Alibaba trace by the scripts in `dataprep/`.

## Layout

```
dataprep/                     rebuild of the A/C/D tables, governance labels,
                              feasibility/support/frontier/channel-attack data
  common.py                   shared paths and trace schemas
  01_build_tables.py          normalize raw CSVs -> per-task placements
  02_feasibility.py           feasible-set spectrum
  03_support.py, 03b_heldout.py, 03c_coarse.py   observed/held-out support
  04_frontier.py              rate-distortion frontier (Blahut-Arimoto sweep)
  05_channel_attack.py        held-out channel attack and null floors
  out_meta/parc_v2_matched_cost.json             matched-cost metadata
validation/acd_secure_v1/three_element_v1/acd_deep_v1/
                              experiment harness; paths are script-relative
  prep_acd_dataset.py         build the 1,261,050-row A/C/D dataset + R
  point1_auth_tensor.py       JTA core (authorization tensor, gap detection)
  point3_evidence.py          TCEB evidence ledger
  point3_rats.py              renewal / freshness verifier
  point4_provenance.py        ERDB hash-chain provenance
  point2_policy_fixtures.py   policy validity fixtures (negative controls)
  run_main_table.py           authorization enforcement table
  run_point2_main.py          placement-privacy table
  run_point2_lp_repair.py     HiGHS LP (MAP floor + TV degeneracy)
  run_point2_stats_cluster.py day-cluster bootstrap for the leakage gap
  run_point3_main.py          TCEB detection table
  run_point3_rats.py          freshness-attestation rows
  run_point4_main.py          ERDB tampering table
  run_point1.py, run_point3.py, run_point4.py    mechanism walk-throughs
  run_published_baselines.py  baseline comparisons
  run_ablation_study.py       component ablation
  run_frontier_tail.py        frontier robustness (tail statistics)
  run_floor_policy_family.py  policy-family sweep (theta = 0..7)
  run_q8_scale_dense.py       asset-scalability sweep
  run_security_experiments.py overhead / attack / sensitivity suite
  run_strengthened_experiments.py  bootstrap CMI, adaptive attacks, tests
  run_trace_main.py           trace-level data-quality facts
  test_*.py                   self-contained unit tests
results/                      result JSONs read by the paper
manifest/paper_numbers.md     every reported number -> file/cell provenance
manifest/extract_and_plot.py  regenerates figures + the manifest
legacy/pef-prototype/         unrelated earlier prototype, kept for history
```

## Reproduction

Requirements: Python 3.10+, `pip install -r requirements.txt`
(`numpy`, `pandas`, `highspy`; `matplotlib` only for the figure script).

1. Download the Alibaba PAI GPU cluster trace v2020 from the Alibaba Cluster
   Trace Program (github.com/alibaba/clusterdata) and unpack it to
   `data/alibaba-cluster-trace-gpu-v2020/raw/` (override with `TRACE_RAW`).
2. Rebuild the derived tables (writes to `dataprep/local_out/`, override with
   `SEC_OUT`):

   ```bash
   cd dataprep
   python 01_build_tables.py && python 02_feasibility.py && python 03_support.py
   python 03b_heldout.py && python 03c_coarse.py
   python 04_frontier.py && python 05_channel_attack.py
   ```

3. Build the A/C/D dataset and the authorization relation R, then run any
   experiment script. Scripts locate `dataprep/local_out/` relative to
   themselves; run them from their own directory:

   ```bash
   cd validation/acd_secure_v1/three_element_v1/acd_deep_v1
   python prep_acd_dataset.py        # -> dataprep/local_out/acd/
   python run_main_table.py          # -> main_table_result.json, ...
   ```

4. `python manifest/extract_and_plot.py` regenerates the figures and
   `manifest/paper_numbers.md` from the measured files.

## Table-to-code map (Section 6 of the paper)

| Item | Script | Result file |
|---|---|---|
| Held-out channel prediction, card-type support | `03b_heldout.py`, `03c_coarse.py` | `support/{heldout,coarse}.json` |
| Rate-distortion frontier | `04_frontier.py` | `out_meta/frontier/frontier_table.csv` |
| Channel attack, null floors | `05_channel_attack.py` | `out_meta/adversary/*.csv` |
| Authorization enforcement (tab:auth) | `run_main_table.py` | `results/main_table_result.json` |
| Placement privacy (tab:privacy) | `run_point2_main.py`, `run_point2_lp_repair.py`, `run_point2_stats_cluster.py` | `results/point2_*_result.json` |
| Baseline comparisons | `run_published_baselines.py` | `results/published_baselines_result.json` |
| TCEB detection (tab:tceb) | `run_point3_main.py`, `run_point3_rats.py` | `results/point3_main_result.json` |
| ERDB tampering (tab:erdb) | `run_point4_main.py` | `results/point4_main_result.json` |
| Overhead (tab:overhead) | `run_security_experiments.py` | `results/security_experiments.json` |
| Component ablation (tab:ablation) | `run_ablation_study.py` | `results/ablation_study.json` |
| Policy-family sweep, frontier tail | `run_floor_policy_family.py`, `run_frontier_tail.py` | `results/*_result.json` |
| Scale sweep | `run_q8_scale_dense.py` | `results/q8_scale_dense_result.json` |
| Strengthened statistics | `run_strengthened_experiments.py` | `results/strengthened_experiments.json` |

## What is deliberately not included

- The raw trace and all derived tables (~GBs; regenerated by `dataprep/`).
- Exploratory variants that back no reported number: the P0/P1 posterior and
  JABRP/JACPP development branches, perturbation and non-degeneracy probes,
  and their pre-registration notes. Their outputs do not appear in the paper.
- Internal manuscripts, review correspondence, and experiment logs that name
  machines, accounts, or users.

`legacy/pef-prototype/` is an earlier, unrelated federated-learning prototype
that used to live at this repository root; it is kept unchanged for history
and is not part of the paper.

## License

MIT (see `LICENSE`).
