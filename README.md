# Non-Decomposable Ternary Authorization for Privacy-Preserving Computation: Gap Detection and an Attainable Placement-Leakage Floor

A research artifact for exact, non-decomposable authorization over the three
privacy-sensitive resource axes of a computing power network — *algorithm*,
*compute*, and *data*. The artifact pairs the four mechanisms of the paper
(JTA, JA-BPRP, TCEB, ERDB) with the full experiment harness: a deterministic
rebuild of the A/C/D tables and governance labels from the Alibaba GPU
cluster trace, the scripts behind every measured table, the result files
from which each reported number is read, and a manifest mapping numbers to
files.

> **Status:** research artifact accompanying a manuscript under review. The
> privacy guarantee is average-case and prior-dependent (explicitly *not*
> differential privacy), and the evaluation is a replay harness rather than
> a production scheduler. See [Caveats & Honest Notes](#caveats--honest-notes)
> for details.

---

## Highlights

- **Exact ternary authorization (JTA).** The decision is one hash-table
  lookup on the full triple $(a, c, d)$, so no unauthorized combination can
  enter the pipeline: on the 1.26M-task trace, independent projections
  silently admit **34%** and pairwise projections **14%** of unauthorized
  combinations, while JTA admits zero at **0.16 µs** per query.
- **Attainable placement-leakage floor (JA-BPRP).** For the placement
  channel, the mutual information between the data asset and the observed
  algorithm–compute pair is bounded below by the algorithm-identity
  leakage, and the bound is met exactly when the compute choice is
  independent of the asset given the algorithm. JA-BPRP attains the floor
  to ten decimal places — **1.068 bits**, a **39.6%** cut from the observed
  habit's 1.767.
- **Evidence binding and provenance (TCEB, ERDB).** TCEB rejects every
  harness-generated evidence-violation class (**6 of 6**) against freshness
  attestation's 2 of 6; ERDB detects every tampering class the harness
  generates (**4 of 4**) against final-output hashing's 1 of 4, with
  integrity stated against an explicit software trust root.
- **Reproducible experiments + manifest.** Every reported number is read
  from a JSON file under `results/`; `manifest/paper_numbers.md` maps each
  number to its file, and one script regenerates the publication figures
  (PDF + 300 DPI PNG).

## Results snapshot

| Component            | Measurement                                    | Value              |
|----------------------|------------------------------------------------|--------------------|
| JTA enforcement      | unauthorized triples admitted                  | 0 / 1,261,050      |
| Independent check    | unauthorized combinations leaked               | 34%                |
| Pairwise check       | unauthorized combinations leaked               | 14%                |
| Static heuristic     | legitimate placements falsely rejected         | 30.6%              |
| JTA query cost       | per placement                                  | 0.16 µs            |
| JA-BPRP placement    | leakage, observed habit → attainable floor     | 1.767 → 1.068 bits |
| TCEB                 | evidence-violation classes rejected            | 6 of 6             |
| ERDB                 | tampering classes detected                     | 4 of 4             |

*Measured on the Alibaba GPU cluster trace (1,261,050 tasks); every number is
reproducible from `results/` via `manifest/paper_numbers.md`.*

---

## Installation

### Recommended (venv + pip)

```bash
git clone https://github.com/Wingspeg/tse
cd tse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### uv alternative

```bash
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

> The harness runs on CPU only. Dependencies: `numpy`, `pandas`, `highspy`
> (HiGHS LP used by the privacy-floor experiment); `matplotlib` is needed
> only by `manifest/extract_and_plot.py`. Requires Python 3.10+; the unit
> tests are verified on 3.14.

---

## Quickstart

The raw Alibaba trace is **not** redistributed here; the derived tables are
regenerated from it, then any measured table can be re-run.

```bash
# 1. Unpack the Alibaba PAI GPU cluster trace v2020 (from the Alibaba
#    Cluster Trace Program) into data/alibaba-cluster-trace-gpu-v2020/raw/
#    — or point TRACE_RAW somewhere else.

# 2. Rebuild the derived tables (writes to dataprep/local_out/).
cd dataprep
python 01_build_tables.py && python 02_feasibility.py && python 03_support.py
python 03b_heldout.py && python 03c_coarse.py
python 04_frontier.py && python 05_channel_attack.py

# 3. Build the A/C/D dataset and the authorization relation R.
cd ../validation/acd_secure_v1/three_element_v1/acd_deep_v1
python prep_acd_dataset.py

# 4. Re-run any measured table; e.g. authorization enforcement.
python run_main_table.py

# 5. Regenerate the figures and the number-to-file manifest.
cd /path/to/tse
python manifest/extract_and_plot.py
```

> Tip: experiment scripts write their JSON next to the data in
> `dataprep/local_out/acd/`; the copies in `results/` are the ones the
> paper reads.

## Experiment scripts

| Script                        | What it produces                                        |
|-------------------------------|---------------------------------------------------------|
| `run_main_table.py`           | Authorization enforcement table (JTA vs baselines)      |
| `run_point2_main.py`          | Placement-privacy table                                 |
| `run_point2_lp_repair.py`     | HiGHS LP: MAP floor and TV degeneracy                   |
| `run_point2_stats_cluster.py` | Day-cluster bootstrap for the leakage gap               |
| `run_point3_main.py`          | TCEB violation-detection table                          |
| `run_point3_rats.py`          | Renewal/freshness-attestation rows                      |
| `run_point4_main.py`          | ERDB tampering-detection table                          |
| `run_published_baselines.py`  | Baseline comparisons across modules                     |
| `run_ablation_study.py`       | Component ablation                                      |
| `run_frontier_tail.py`        | Frontier robustness (tail statistics)                   |
| `run_floor_policy_family.py`  | Policy-family sweep (θ = 0…7)                           |
| `run_q8_scale_dense.py`       | Asset-scalability sweep                                 |
| `run_security_experiments.py` | Overhead / attack / sensitivity suite                   |
| `run_strengthened_experiments.py` | Bootstrap CMI, adaptive attacks, statistics         |
| `run_trace_main.py`           | Trace-level data-quality facts                          |
| `test_*.py`                   | Self-contained unit tests (CPU only)                    |

## Project layout

```
tse/
├── dataprep/               # deterministic rebuild of the A/C/D tables,
│   │                       #   governance labels, feasibility/support/
│   │                       #   frontier/channel-attack data
│   ├── common.py           # shared paths and trace schemas
│   ├── 01_build_tables.py  # normalize raw CSVs
│   ├── 02_feasibility.py   # feasible-set spectrum
│   ├── 03_support.py       # observed support
│   ├── 03b_heldout.py      # held-out support
│   ├── 03c_coarse.py       # coarse channel evidence
│   ├── 04_frontier.py      # rate-distortion frontier (Blahut-Arimoto)
│   ├── 05_channel_attack.py# held-out channel attack and null floors
│   └── out_meta/           # matched-cost metadata
├── validation/acd_secure_v1/three_element_v1/acd_deep_v1/  # experiment harness
│   ├── point1_auth_tensor.py    # JTA core
│   ├── point3_evidence.py       # TCEB evidence ledger
│   ├── point3_rats.py           # renewal / freshness verifier
│   ├── point4_provenance.py     # ERDB hash-chain provenance
│   ├── point2_policy_fixtures.py# policy validity fixtures
│   ├── prep_acd_dataset.py      # build the 1.26M-row A/C/D dataset + R
│   ├── run_*.py                 # one script per measured table
│   └── test_*.py                # unit tests
├── results/                # result JSONs read by the paper
├── manifest/
│   ├── paper_numbers.md    # every number → file/cell provenance
│   └── extract_and_plot.py # regenerates figures + the manifest
├── legacy/pef-prototype/   # unrelated earlier prototype (history only)
├── requirements.txt
├── README.md / README.zh.md
├── CITATION.cff
└── LICENSE                 # MIT
```

## How the four mechanisms fit together

```
                       placement query (a, c, d)
                                 │
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ JTA — exact gap detection + rejection         │
            │   (a,c,d) ∈ R?   O(1) hash lookup             │
            │   34% / 14% gaps found in projections         │
            └────────────────────┬─────────────────────────┘
                                 │  admitted placements S_(a,d)
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ JA-BPRP — randomized placement at the floor   │
            │   I(Z;O) ≥ I(Z;A), attained: 1.068 bits       │
            │   draw on the common authorized support       │
            └────────────────────┬─────────────────────────┘
                                 │  scheduled task
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ TCEB — task-interval-capacity evidence        │
            │   renewal scheduling + freshness checks       │
            └────────────────────┬─────────────────────────┘
                                 │  execution on compute c
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ ERDB — hash-chain execution provenance        │
            │   segment/transcript binding, derived data    │
            └──────────────────────────────────────────────┘
```

## Configuration

Two environment variables relocate the inputs and outputs; everything else
is fixed in the scripts (each run script keeps its constants at the top).

| Variable    | Default                                     | Meaning                        |
|-------------|---------------------------------------------|--------------------------------|
| `TRACE_RAW` | `data/alibaba-cluster-trace-gpu-v2020/raw`  | raw Alibaba trace directory    |
| `SEC_OUT`   | `dataprep/local_out`                        | derived tables and outputs     |

## Development

```bash
# Unit tests (CPU only, <1 s)
cd validation/acd_secure_v1/three_element_v1/acd_deep_v1
python -m unittest discover -p 'test_*.py' -v
```

## Caveats & honest notes

This is a **research artifact**, not a production security library. The
points to be aware of when reading the code or the paper:

1. **Average-case, prior-dependent guarantee.** The JA-BPRP floor is mutual
   information under the trace's empirical prior. It is *not* differential
   privacy and carries no composition bound; §5 of the paper states this
   rather than borrowing the DP label.
2. **Replay harness, not production.** Every number comes from replaying
   the Alibaba trace. The JTA row compares an implementation with the
   relation it encodes — an implementation check that excludes
   implementation error and says nothing about an adversary without the
   policy.
3. **Fixture-bound modules.** TCEB and ERDB detection is measured against
   harness-generated violation classes on trace tasks; ERDB runs on 10% of
   instances; the alphabet-scalability points are synthetic. Each is
   labeled at its table.
4. **What is not included.** The raw trace and all derived tables (size and
   redistribution terms; rebuilt by `dataprep/`), and exploratory
   variants that back no reported number (the P0/P1 posterior and
   JABRP/JACPP development branches).
5. **Legacy directory.** `legacy/pef-prototype/` is an unrelated earlier
   federated-learning prototype that used to live at this repository root;
   it is kept unchanged for history and is not part of this artifact.

## Citation

If you use this artifact in academic work, please cite the accompanying
paper (under review, to be added). A `CITATION.cff` file is included for
GitHub's built-in citation support.

## License

MIT — see [LICENSE](LICENSE).
