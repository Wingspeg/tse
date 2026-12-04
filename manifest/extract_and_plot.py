#!/usr/bin/env python3
"""Extract paper-ready numbers and draw the three experiment figures.

Sources (all pre-existing measurements; nothing is re-run here):
  dataprep/out_meta/frontier/frontier_table.csv   rate-distortion frontier (04_frontier.py)
  dataprep/out_meta/adversary/adversary_table.csv channel-attack held-out (05_channel_attack.py)
  dataprep/out_meta/adversary/estimator_floors.csv measured null floors
  dataprep/out_meta/feas/spectrum.json             feasible-set spectrum (02_feasibility.py)
  dataprep/out_meta/support/{coarse,heldout}.json  coarse/fine channel evidence (03b/03c)
  dataprep/out_meta/reports/quality.json           trace data-quality facts
  results/*.json                                   four-module system suite

Writes figures/fig-{frontier,sensitivity,scale}.{pdf,png} and
manifest/paper_numbers.md (every number with its provenance).
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_META = os.path.join(ROOT, "dataprep", "out_meta")
RESULTS = os.path.join(ROOT, "results")
FIGDIR = os.path.join(ROOT, "figures")
NUMDOC = os.path.join(ROOT, "manifest", "paper_numbers.md")

DIM = {"algo": r"workload label $w$", "tenant": r"job owner $u$", "datagroup": r"data group $g$"}
DIMSHORT = {"algo": "workload $w$", "tenant": "owner $u$", "datagroup": "group $g$"}
COLOR = {"algo": "#1f6f8b", "tenant": "#a33a3d", "datagroup": "#3f7d20"}

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8,
    "axes.labelsize": 8.5,
    "axes.titlesize": 8.5,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 7.2,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.labelsize": 7.5,
    "lines.linewidth": 1.1,
    "figure.dpi": 300,
    "savefig.bbox": "tight",
    "axes.grid": True,
    "grid.linewidth": 0.4,
    "grid.alpha": 0.35,
})

lines = []          # evidence log for paper_numbers.md
notes = []


def log(title, *pairs):
    lines.append(f"\n### {title}")
    for pr in pairs:
        k, v = pr if isinstance(pr, (tuple, list)) else (title, pr)
        lines.append(f"- `{k}` = {v}")


def fnum(x, n=4):
    return f"{float(x):.{n}f}"


# ---------------------------------------------------------------- frontier
def load_frontier():
    rows = [r for r in csv.DictReader(open(os.path.join(OUT_META, "frontier", "frontier_table.csv")))
            if r["dist"] == "D_dur" and r["mc"] == "500" and r["winsor"] == "20.0"]
    out = {}
    for s in ("algo", "tenant", "datagroup"):
        ss = sorted((r for r in rows if r["source"] == s), key=lambda r: float(r["beta"]))
        sweep = [(float(r["beta"]), float(r["leakage_bits"]), float(r["distortion"]),
                  float(r["capacity_overflow"]), float(r["overflow_vs_obs"]),
                  r["implementable"] == "True", float(r["map_acc"])) for r in ss]
        eps_min = min(sweep, key=lambda p: p[1])
        bys = sorted(sweep, key=lambda q: q[2])
        # local slope of epsilon against the time ratio, using the adjacent
        # beta-bracket whose midpoint is closest to r = 1.02
        rate, at = None, None
        cands = [(abs((a[2] + b[2]) / 2 - 1.02), a, b)
                 for a, b in zip(bys, bys[1:]) if a[2] != b[2]]
        if cands:
            _, a, b = min(cands, key=lambda c: c[0])
            rate = (b[1] - a[1]) / (b[2] - a[2])
            at = (a[2], b[2])
        impl = [p for p in sweep if p[5]]
        out[s] = dict(
            symbols=int(ss[0]["symbols"]),
            eps_habit=float(ss[0]["obs_bits"]), acc_habit=float(ss[0]["obs_acc"]),
            over_habit=float(ss[0]["obs_over"]),
            eps_uni=float(ss[0]["uni_bits"]),
            eps_cheap=float(ss[0]["cheap_bits"]), r_cheap=float(ss[0]["cheap_d"]),
            eps_min=eps_min[1], r_min=eps_min[2], beta_min=eps_min[0],
            over_min=eps_min[4], impl_min=eps_min[5],
            rate=rate, rate_at=at,
            impl_r=(min(p[2] for p in impl), max(p[2] for p in impl)) if impl else None,
            impl_eps=(min(p[1] for p in impl), max(p[1] for p in impl)) if impl else None,
            n_impl=len(impl), n=len(sweep),
            sweep=sweep,
        )
    return out


FR = load_frontier()
log("Frontier anchors (frontier_table.csv, D_dur / min_cell=500 / winsor=20)")
for s, d in FR.items():
    log(DIMSHORT[s],
        ("|alphabet| (filtered)", d["symbols"]),
        ("eps_habit", fnum(d["eps_habit"], 5)),
        ("habit MAP accuracy", fnum(d["acc_habit"])),
        ("habit capacity overflow", fnum(d["over_habit"], 5)),
        ("eps at uniform", fnum(d["eps_uni"], 5)),
        ("eps at utility optimum", fnum(d["eps_cheap"], 5)),
        ("time ratio at utility optimum", fnum(d["r_cheap"])),
        ("eps_min (beta=%.3g)" % d["beta_min"], fnum(d["eps_min"], 5)),
        ("time ratio at eps_min", fnum(d["r_min"])),
        ("overflow_vs_habit at eps_min", fnum(d["over_min"], 5)),
        ("implementable at eps_min", d["impl_min"]),
        ("slope deps/dr near r=1.02", None if d["rate"] is None else fnum(d["rate"])),
        ("slope bracket r", None if d["rate_at"] is None else tuple(fnum(x) for x in d["rate_at"])),
        ("implementable r window", d["impl_r"]),
        ("implementable eps window", d["impl_eps"]),
        ("implementable points", f"{d['n_impl']}/{d['n']}"))

# ------------------------------------------------------------- adversary
adv = list(csv.DictReader(open(os.path.join(OUT_META, "adversary", "adversary_table.csv"))))
floors = list(csv.DictReader(open(os.path.join(OUT_META, "adversary", "estimator_floors.csv"))))

design = [r for r in adv if r["tier"] == "R1" and r["point"] != "trace"]
agree = {}
for s in ("algo", "tenant", "datagroup"):
    g = [r for r in design if r["source"] == s]
    agree[s] = (len(g), max(abs(float(r["eps_net"]) - float(r["eps_theory_phat"])) for r in g))
log("Held-out agreement, tier R1, 33 designed policy points (adversary_table.csv)")
for s, (n, gap) in agree.items():
    log(DIMSHORT[s], ("rows", n), ("max |eps_net - eps_theory_phat| (bits)", fnum(gap)))

ladder = {}
for col in ("eps_theory", "eps_theory_phat", "eps_net"):
    tot = bad = 0
    seen = {}
    for r in adv:
        if r["tier"] in ("R1", "R2", "R3"):
            seen.setdefault((r["source"], r["point"]), {})[r["tier"]] = float(r[col])
    for v in seen.values():
        seq = [v[t] for t in ("R1", "R2", "R3") if t in v]
        for a, b in zip(seq, seq[1:]):
            tot += 1
            if b + 1e-9 < a:
                bad += 1
    ladder[col] = (tot, bad)
log("Side-information ladder R1<R2<R3 (per source x policy point)",
    *[ (k, f"{v[0]} pairs, {v[1]} violations") for k, v in ladder.items() ])

r4 = {r["source"]: r for r in adv if r["tier"] == "R4" and r["point"] == "trace"}
log("Fine layer (R4 = machine id), habit policy")
for s, r in r4.items():
    log(DIMSHORT[s], ("n_cells", r["n_cells"]), ("eps_theory", r["eps_theory"]),
        ("eps_net", r["eps_net"]), ("measured null floor", r["eps_null_floor"]),
        ("held-out accuracy", r["acc_mean"]), ("chance", r["chance"]),
        ("accuracy lift", r["acc_lift"]), ("H(X) bits", r["H_X"]))

trace_rows = [r for r in adv if r["point"] == "trace"]
log("Channel attack, habit policy, all tiers")
for r in trace_rows:
    log(f"{DIMSHORT[r['source']]} {r['tier']} [{r['observation']}] cells={r['n_cells']}",
        ("eps_theory", r["eps_theory"]), ("eps_net", r["eps_net"]),
        ("null floor", r["eps_null_floor"]), ("chance", r["chance"]),
        ("acc_mean", r["acc_mean"]), ("lift", r["acc_lift"]),
        ("eps_net/H(X)", r["eps_net_over_H_X"]))

log("Estimator floors (estimator_floors.csv)")
for r in floors:
    log(f"{r['source']} {r['tier']} alpha={r['alpha']}",
        ("cells", f"{r['n_cells_populated']}/{r['n_cells']}"),
        ("null eps", r["null_eps"]), ("sd", r["null_eps_sd"]),
        ("n_scored", r["n_scored"]))

# ------------------------------------------------------------ feasibility
spec = json.load(open(os.path.join(OUT_META, "feas", "spectrum.json")))
d_ = spec["decision_arr"]["n_F_dyn"]
log("Feasible-set spectrum (spectrum.json, decision_arr / n_F_dyn)")
log("GPU decisions",
    ("n", spec["decision_arr"]["n"]),
    ("Pr[|F|=1] (pct)", d_["one_pct"]),
    ("Pr[|F|=0] (pct)", d_["zero_pct"]),
    ("Pr[|F|<=4] (pct)", d_["le4_pct"]),
    ("median |F|", d_["median"]),
    ("mean |F|", d_["mean"]),
    ("p90/p99/max |F|", (d_["p90"], d_["p99"], d_["max"])),
    ("obs in F (pct)", spec["decision_arr"]["obs_in_F_pct"]),
    ("multi-machine tasks (pct)", spec["multi_machine_task_pct"]))

coarse = json.load(open(os.path.join(OUT_META, "support", "coarse.json")))
held = json.load(open(os.path.join(OUT_META, "support", "heldout.json")))
log("Coarse/fine channel facts (coarse.json)")
for k in ("H_T_bits", "H_T_given_U_bits", "I(A;T)_bits", "I(U;T)_bits", "I(D;T)_bits",
          "I(A;T|U)_bits", "I(D;T|U)_bits", "H_A_bits", "H_U_bits"):
    log(k, coarse[k])
log("Coarse support size by cell (frac_eq_1 = type fully determined)")
for k in ("coarse_support_per_user", "coarse_support_per_workload", "coarse_support_per_group",
          "coarse_support_per_user_workload"):
    v = coarse[k]
    log(k, ("cells", v["cells"]), ("frac_eq_1", v["frac_eq_1"]),
        ("frac_eq_1 weighted", v["frac_eq_1_weighted"]), ("frac_ge_4", v["frac_ge_4"]),
        ("log2 support weighted", v["log2_support_weighted"]))
log("Held-out prediction of card type (coarse_heldout)")
for k, v in coarse["coarse_heldout"].items():
    log(k, ("cells", v["cells"]), ("acc_heldout", v["modal_acc_heldout"]),
        ("acc_baseline", v["modal_acc_baseline"]), ("excess_log2", v["excess_log2"]))
log("No-information baselines (coarse.json.baseline_no_information)")
for k, v in coarse["baseline_no_information"].items():
    log(k, v)
log("Fine-layer held-out MI lower bounds (heldout.json.heldout_mi)")
for k, v in held["heldout_mi"].items():
    log(k, ("H_M|C bits", v["H_M_given_C_bits"]), ("heldout CE bits", v["heldout_CE_M_given_CX_bits"]),
        ("I lower bound bits", v["I_lower_bound_bits"]),
        ("test coverage of train support", v["test_coverage_of_train_support"]))
log("Fine-layer mode accuracy (heldout.json)")
for k in ("U", "UA", "D", "DT", "R"):
    v = held[k]
    log(k, ("strata", v["strata"]), ("modal_acc_pooled", v["modal_acc_pooled"]),
        ("frac support==1", v["frac_support_te_eq_1"]),
        ("test placements", v["test_placements"]))
log("Declared card type (coarse.json.declared_type)")
log("declared_type", ("placement pct", coarse["declared_type"]["placement_pct"]),
    ("agreement spec vs observed pct", coarse["declared_type"]["agreement_spec_vs_observed_pct"]))

qual = json.load(open(os.path.join(OUT_META, "reports", "quality.json")))
log("Trace scale / quality (quality.json)")
log("tasks", ("rows", qual["tasks"]["rows"]), ("gpu task pct", qual["tasks"]["gpu_task_pct"]),
    ("frac plan_gpu<=1", qual["tasks"]["plan_gpu_frac_le1"]),
    ("delay p50/p90/p99 s", qual["tasks"]["delay_quantiles_s"]))
log("instances", ("rows", qual["instances"]["rows"]), ("usable", qual["instances"]["usable_rows"]),
    ("gpu instances", qual["instances"]["gpu_instances"]))
log("cluster", ("packing rate", qual["linkage"]["cluster_gpu_demand_packing_rate"]),
    ("distinct machines seen by gpu", qual["linkage"]["distinct_machines_seen_by_gpu"]),
    ("machines by type", qual["machines"]["by_gpu_type"]))
log("assets", ("unique users", qual["jobs"]["unique_users"]),
    ("unique task names", qual["jobs"]["unique_job_names"]),
    ("group_unique", qual["group_tag"]["group_unique"]),
    ("workload values", qual["group_tag"]["workload_values"]))

# ---------------------------------------------------------------- system
J = lambda name: json.load(open(os.path.join(RESULTS, name)))
sec = J("security_experiments.json")
stre = J("strengthened_experiments.json")
dense = J("q8_scale_dense_result.json")
p2 = J("point2_main_result.json")
p3 = J("point3_main_result.json")
p4 = J("point4_main_result.json")
abl = J("ablation_study.json")
pub = J("published_baselines_result.json")
main1 = J("main_table_result.json")
ds = J("acd_dataset_summary.json")

log("Dataset (acd_dataset_summary.json)", *[(k, v) for k, v in ds.items()])
log("JTA main table (main_table_result.json)")
for m, v in main1["methods"].items():
    log(m, *sorted(v.items()))
log("JA-BPRP main table, full-data point estimates (point2_main_result.json)")
for m, v in p2["methods"].items():
    log(m, *sorted(v.items()))
log("TCEB matrix, accept counts (point3_main_result.json)")
for m, v in p3["methods"].items():
    log(m, *sorted((k, f"{x['reject']}/{x['accept']+x['reject']} rejected") for k, x in v.items()))
log("ERDB matrix, reject counts (point4_main_result.json)")
for m, v in p4["methods"].items():
    log(m, *sorted((k, x["reject"]) for k, x in v.items()))
log("Overhead (security_experiments.json.overhead)", *sorted(sec["overhead"]["overhead"].items()))
log("Threshold sensitivity (security_experiments.json.sensitivity)")
for r in sec["sensitivity"]["sensitivity"]:
    log(f"tau={r['threshold']}", ("R_size_est", r["R_size_est"]), ("tp", r["tp"]), ("fn", r["fn"]),
        ("fp", r["fp"]), ("detection", r["detection_rate"]), ("false reject", r["false_reject_rate"]))
log("Placement scalability (security_experiments.json.scalability)")
for r in sec["scalability"]["scalability"]:
    log(f"n={r['placements']}", ("lookup s", r["jta_lookup_sec"]), ("per op us", round(1e6 * r["jta_lookup_sec"] / r["placements"], 4)),
        ("projection s", r["projection_sec"]), ("|beta|", r["beta_size"]), ("|R|", r["R_size"]))
log("Asset scalability (strengthened_experiments.json.Q8)")
for r in stre["Q8_asset_scalability"]:
    log(f"A={r['n_A']} C={r['n_C']} D={r['n_D']}", ("|R|", r["R_size"]), ("|beta|", r["beta_size"]),
        ("projection s", r["projection_sec"]), ("per op us", r["lookup_per_op_us"]))
log("Attacks (security_experiments.json.attacks / strengthened Q10)")
for r in sec["attacks"]["attacks"]:
    log(r["attack"], ("attempts", r["attempts"]), ("detected", r["jta_detected"]),
        ("rate", r["detection_rate"]))
for r in stre["Q10_adaptive_attacks"]:
    log(r["attack"], ("attempts", r["attempts"]), ("detected", r["detected"]), ("rate", r["detection_rate"]))
log("Bootstrap CMI (strengthened_experiments.json.Q4)",
    *[(k, v) for k, v in stre["Q4_bootstrap_cmi"].items()])
log("Wilcoxon (strengthened_experiments.json.Q12)", *sorted(stre["Q12_statistical_tests"].items()))
log("Ablation (ablation_study.json)")
for grp in ("jta_ablation", "jabrp_ablation", "tceb_ablation", "erdb_ablation"):
    for k, v in abl[grp].items():
        log(f"{grp}.{k}", *sorted(v.items()) if isinstance(v, dict) else [("cmi_bits", v)])
log("Published baselines (published_baselines_result.json)")
for pt, blk in pub.items():
    if isinstance(blk, dict) and "methods" in blk:
        for m, v in blk["methods"].items():
            log(f"{pt}.{m}", *sorted((k, (f"{x['reject']}rej/{x['accept']}acc" if isinstance(x, dict) else x))
                                     for k, x in v.items()))
log("TCEB unified full-data re-run (strengthened_experiments.json.Q7)",
    *sorted(stre["Q7_unified_tceb"].items()))

with open(NUMDOC, "w") as fh:
    fh.write("# Numbers used in Section 6, with provenance\n")
    fh.write("\n".join(lines) + "\n")
print("wrote", NUMDOC, len(lines), "lines")

# ============================================================== figures
os.makedirs(FIGDIR, exist_ok=True)


def save(fig, name):
    fig.savefig(os.path.join(FIGDIR, name + ".pdf"))
    fig.savefig(os.path.join(FIGDIR, name + ".png"), dpi=300)
    plt.close(fig)
    print("wrote figures/" + name + ".pdf/.png")


# --- Fig 1: rate-distortion frontier
fig, ax = plt.subplots(figsize=(3.4, 2.5))
for s in ("algo", "tenant", "datagroup"):
    sp = FR[s]["sweep"]
    pts = sorted(sp, key=lambda p: p[2])
    xs = [p[2] for p in pts]
    ys = [p[1] for p in pts]
    impl = [p[5] for p in pts]
    ax.plot(xs, ys, color=COLOR[s], label=DIMSHORT[s])
    # mark the segment that exceeds the habit capacity overflow
    for i in range(len(pts) - 1):
        if not impl[i] or not impl[i + 1]:
            ax.plot(xs[i:i + 2], ys[i:i + 2], color=COLOR[s], lw=2.6, alpha=0.28,
                    solid_capstyle="butt")
    for p in pts:
        if abs(p[2] - 1.02) < 0.03:
            ax.plot(p[2], p[1], "o", ms=3.2, color=COLOR[s], mec="none")
ax.axvline(1.0, color="0.4", lw=0.6, ls=(0, (3, 2)))
ax.annotate("habit $r=1$", xy=(1.0, 1.52), xytext=(1.012, 1.52), fontsize=6.6, color="0.3")
ax.set_xlabel(r"time ratio $r$  (JCT / habit, $\times$)")
ax.set_ylabel(r"leakage $\varepsilon_X=I(X;T)$  (bits)")
ax.set_xlim(0.84, 1.45)
ax.set_ylim(0, 1.75)
ax.legend(frameon=False, loc="upper right")
fig.tight_layout()
save(fig, "fig-frontier")

# --- Fig 2: governance threshold sensitivity
sens = sec["sensitivity"]["sensitivity"]
taus = [r["threshold"] for r in sens]
det = [100 * r["detection_rate"] for r in sens]
frj = [100 * r["false_reject_rate"] for r in sens]
rsz = [r["R_size_est"] for r in sens]
fig, ax = plt.subplots(figsize=(3.4, 2.35))
ax.plot(taus, det, "o-", ms=3.4, color="#1f6f8b", label="unauthorized blocked")
ax.set_xlabel(r"governance threshold $\theta$ in $\ell_{\mathrm{sen}}+\ell_{\mathrm{priv}}+\ell_{\mathrm{trust}}\geq\theta$")
ax.set_ylabel("detection rate (%)")
ax.set_ylim(-4, 104)
ax2 = ax.twinx()
ax2.plot(taus, frj, "s--", ms=3.4, color="#a33a3d", label="legitimate rejected")
ax2.set_ylabel("false-reject rate (%)")
ax2.set_ylim(-4, 104)
ax2.grid(False)
lns = ax.get_lines() + ax2.get_lines()
ax.legend(lns, [l.get_label() for l in lns], frameon=False, loc="upper left",
          fontsize=6.6, handlelength=1.6)
ax.annotate("reference\n$\\theta=4$", xy=(4, 100), xytext=(4.9, 62), fontsize=6.8,
            arrowprops=dict(arrowstyle="-", lw=0.5, color="0.35"))
fig.tight_layout()
save(fig, "fig-sensitivity")

# --- Fig 3: scalability (workload size, then authorization-set growth)
sc = sec["scalability"]["scalability"]
q8 = stre["Q8_asset_scalability"]
fig, axes = plt.subplots(1, 2, figsize=(3.4, 2.05))
a = axes[0]
n = [r["placements"] / 1e6 for r in sc]
per = [1e6 * r["jta_lookup_sec"] / r["placements"] for r in sc]
a.plot(n, per, "o-", ms=3.2, color="#1f6f8b")
a.set_xlabel("placements (millions)")
a.set_ylabel(r"lookup per placement ($\mu$s)")
a.set_ylim(0, 0.3)
a.set_title("workload size", y=1.03, fontsize=8)
a.text(0.06, 0.82, r"$|R|$ fixed", transform=a.transAxes, fontsize=6.4, color="0.35")
b = axes[1]
q8d = dense["asset_scalability_dense"]
rs = [r["R_size"] for r in q8d]
b.plot(rs, [r["projection_sec"] for r in q8d], "s-", ms=3.2, color="#a33a3d")
b.set_xscale("log")
b.set_yscale("log")
b.set_xlabel(r"authorization set $|R|$")
b.set_ylabel("projection time (s)")
b.set_title("alphabet growth", y=1.03, fontsize=8)
b.text(0.04, 0.97, r"$(|A|,|C|,|D|)$" + "\n" + r"$(10,4,100)$" + "\n" + r"$\to(50,10,5000)$",
       transform=b.transAxes, fontsize=5.5, color="0.35",
       ha="left", va="top", linespacing=1.15)
b.set_xticks([rs[0], rs[3], rs[-1]])
b.set_xticklabels(["1.2k", "62k", "751k"], fontsize=6.6)
fig.tight_layout()
save(fig, "fig-scale")

print("\n--- frontier summary ---")
for s, d in FR.items():
    print(f"{DIMSHORT[s]:>12}  |X|={d['symbols']:>4}  eps_habit={d['eps_habit']:.5f}  "
          f"eps_cheap={d['eps_cheap']:.5f} (r={d['r_cheap']:.4f})  eps_min={d['eps_min']:.5f} "
          f"(r={d['r_min']:.4f}, impl={d['impl_min']})  rate@1.02={d['rate']}")
