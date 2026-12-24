#!/usr/bin/env python3
"""Report 7 figures. Inputs: runs/rq1/results/*.json + rq1_per_pod_stats.json (rq1_per_pod_reanalysis.py),
runs/r7/r7_summary.csv + r7_stats.json (r7_analyze.py). Output: Project Report 7/figs/"""
import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Project Report 7", "figs")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, AQUA, INK, GREY, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#8a8a8a", "#e6e5e0"
plt.rcParams.update({"font.size": 9, "font.family": "serif"})
rng = np.random.default_rng(1)
PP = json.load(open(os.path.join(ROOT, "runs", "rq1", "rq1_per_pod_stats.json")))["10000"]
S7 = json.load(open(os.path.join(ROOT, "runs", "r7", "r7_stats.json")))
D7 = pd.read_csv(os.path.join(ROOT, "runs", "r7", "r7_summary.csv"))


def tidy(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


# ---- Figure 1: (a) per-pod blocked share vs size; (b) leave-one-size-out prediction vs measured --------
runs = []
for f in glob.glob(os.path.join(ROOT, "runs", "rq1", "results", "*.json")):
    r = json.load(open(f))
    if r["mttf"] == 10000:
        runs.append(dict(pods=r["pods"], q=100 * sum(r["pod_share"].values()) / r["pods"], blocked=100 * r["dat_blocked"]))
runs = pd.DataFrame(runs)
sizes = sorted(runs.pods.unique())
fig, (a, b) = plt.subplots(1, 2, figsize=(6.4, 3.3), dpi=300, gridspec_kw={"width_ratios": [1.15, 1]})
qp = PP["pooled_q"]
margin = PP["weighted_slope_per_doubling"]["margin_q_for_3pt_at_261"]
a.axhspan(qp - margin, qp + margin, color=BLUE, alpha=0.13, linewidth=0, label="Change that would move\n261 pods by ±3% of the year")
a.axhline(qp, color=BLUE, linewidth=1.2, label=f"All sizes pooled ({qp:.2f}%)")
x = runs.pods.values * np.exp(rng.uniform(-0.05, 0.05, len(runs)))
a.scatter(x, runs.q, s=12, color=INK, alpha=0.6, linewidths=0, zorder=3, label="One trace")
for n in sizes:
    v = PP["by_size"][str(n)]
    a.errorbar(n, v["q_mean"], yerr=[[v["q_mean"] - v["q_ci"][0]], [v["q_ci"][1] - v["q_mean"]]], fmt="_",
               color=ORANGE, markersize=12, mew=2, elinewidth=1.4, capsize=0, zorder=4)
a.plot([], [], color=ORANGE, linewidth=1.4, marker="_", markersize=10, mew=2, label="Mean, 95% CI")
a.set_xscale("log")
a.set_xticks(sizes)
a.set_xticklabels(sizes)
a.minorticks_off()
a.set_xlabel("Number of pods")
a.set_ylabel("Per-pod blocked share (% of year)")
a.set_ylim(0.2, 0.62)
a.set_title("(a) Each pod's blocked share", fontsize=9, loc="left")
tidy(a)
a.legend(frameon=False, fontsize=6.3, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
lo = PP["leave_one_size_out"]
pr = [lo[str(n)]["predicted"] for n in sizes]
ms = [lo[str(n)]["measured"] for n in sizes]
b.plot([0, 75], [0, 75], color=GREY, linewidth=0.8, linestyle="--")
for n, p_, m_ in zip(sizes, pr, ms):
    g = lo[str(n)]
    b.errorbar(p_, m_, yerr=[[m_ - (p_ + g["gap_ci"][0])], [(p_ + g["gap_ci"][1]) - m_]], fmt="o", color=BLUE,
               markersize=4.5, elinewidth=1.1, capsize=0, zorder=3)
    b.annotate(f"{n} pods", (p_, m_), xytext=(6, -10), textcoords="offset points", fontsize=7, color=INK)
b.set_xlim(0, 75)
b.set_ylim(0, 75)
b.set_xlabel("Predicted from the other sizes (%)")
b.set_ylabel("Measured blocked share (%)")
b.set_title("(b) Leave-one-size-out test", fontsize=9, loc="left")
tidy(b, "both")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig1_per_pod.png"))

# ---- Figure 2: paired change in blocked share for each burst type -----------------------------------
ORDER = [("placebo_f26", "Placebo (same edit,\nno bursts), 26%"),
         ("fabspine4_f26", "Fabric switch, 4 spine\nlinks, 26%"),
         ("fabup4_f26", "Fabric switch, 4 ToRs'\nuplinks, 26%"),
         ("xpod8_f26", "Spine switch, links in\n8 pods, 26%"),
         ("tor2_f02", "One ToR, 2 uplinks, 2%"),
         ("tor2_f05", "One ToR, 2 uplinks, 5%"),
         ("tor2_f10", "One ToR, 2 uplinks, 10%"),
         ("tor2_f26", "One ToR, 2 uplinks, 26%"),
         ("tor4_f26", "One ToR, all 4 uplinks, 26%")]
ORDER = [o for o in ORDER if o[0] in S7["arms"]]
piv = D7.pivot(index="base", columns="arm", values="blocked")
fig, ax = plt.subplots(figsize=(6.2, 3.4), dpi=300)
ax.axvspan(-3, 3, color=GREY, alpha=0.15, linewidth=0)
ax.axvline(0, color=GREY, linewidth=0.8)
for i, (arm, lab) in enumerate(ORDER):
    y = len(ORDER) - 1 - i
    dlt = (piv[arm] - piv["base"]).dropna().values
    st = S7["arms"][arm]
    c = ORANGE if arm.startswith("tor") else BLUE if arm != "placebo_f26" else GREY
    ax.scatter(dlt, y + rng.uniform(-0.17, 0.17, len(dlt)), s=9, color=c, alpha=0.45, linewidths=0, zorder=2)
    ax.errorbar(st["delta"], y, xerr=[[st["delta"] - st["delta_ci"][0]], [st["delta_ci"][1] - st["delta"]]], fmt="o",
                color=INK, markersize=4, elinewidth=1.3, capsize=0, zorder=4)
    ax.annotate(f"{st['delta']:+.1f}", (st["delta_ci"][1], y), xytext=(5, 0), textcoords="offset points",
                va="center", fontsize=7, color=INK)
ax.set_yticks(range(len(ORDER)))
ax.set_yticklabels([o[1] for o in ORDER][::-1], fontsize=7)
ax.set_xlabel("Change in 24-pod blocked share vs. same trace without bursts (% of year)")
ax.text(0, len(ORDER) - 0.35, "±3% band", ha="center", fontsize=6.5, color=GREY)
tidy(ax, "x")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig2_burst_effects.png"))

# ---- Figure 3: per-pod blocked share against the number of ToR-uplink pairs injected -----------------
dose = D7[D7.arm.isin(["base", "tor2_f02", "tor2_f05", "tor2_f10", "tor2_f26"])].copy()
dose["ppp"] = dose.bursts / 24
fig, ax = plt.subplots(figsize=(4.6, 2.8), dpi=300)
ax.scatter(dose.ppp, dose.q, s=12, color=ORANGE, alpha=0.6, linewidths=0, zorder=3, label="One trace")
m = dose.groupby("arm")[["ppp", "q"]].mean().sort_values("ppp")
ax.plot(m.ppp, m.q, color=INK, linewidth=1, marker="o", markersize=3.5, zorder=4, label="Average of 10 traces")
ds = S7["dose"]
xx = np.linspace(0, dose.ppp.max(), 50)
q0 = m.q.iloc[0]
ax.plot(xx, q0 + ds["slope_low"] * xx, color=BLUE, linewidth=1.2, linestyle="--",
        label=f"Straight line fitted to 0–5%:\n{ds['days_per_pair']:.2f} blocked days per pair")
for arm, r in m.iterrows():
    if arm != "base":
        ax.annotate(f"f = {int(arm[-2:])}%", (r.ppp, r.q), xytext=(4, -11), textcoords="offset points", fontsize=7)
ax.set_xlabel("Two-uplink bursts per pod per year")
ax.set_ylabel("Per-pod blocked share (% of year)")
ax.set_ylim(0, None)
tidy(ax)
ax.legend(frameon=False, fontsize=6.5, loc="upper left")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig3_dose.png"))

# ---- Figure 4: what the blocking ToR had left, by burst type -----------------------------------------
LAB = {"base": "No bursts", "placebo_f26": "Placebo", "fabspine4_f26": "Fabric, spine side",
       "fabup4_f26": "Fabric, ToR side", "xpod8_f26": "Spine switch", "tor2_f26": "ToR, 2 uplinks",
       "tor4_f26": "ToR, 4 uplinks"}
arms = [k for k in LAB if k in S7["arms"]]
a_ = np.array([S7["arms"][k]["paths_split"]["p97_144"] for k in arms], float)
b_ = np.array([S7["arms"][k]["paths_split"]["le96"] for k in arms], float)
tot = a_ + b_
fig, ax = plt.subplots(figsize=(5.4, 2.6), dpi=300)
xs = np.arange(len(arms))
ax.bar(xs, 100 * a_ / tot, width=0.62, color=BLUE, edgecolor="white", linewidth=1.5,
       label="97–144 paths (one uplink + spine links down)")
ax.bar(xs, 100 * b_ / tot, bottom=100 * a_ / tot, width=0.62, color=ORANGE, edgecolor="white", linewidth=1.5,
       label="96 paths (two uplinks down, at the limit)")
for xi, ai, n in zip(xs, 100 * a_ / tot, tot):
    ax.text(xi, ai / 2, f"{ai:.0f}%", ha="center", va="center", fontsize=7, color="white")
    ax.text(xi, 101.5, f"n={int(n)}", ha="center", va="bottom", fontsize=6, color=INK)
ax.set_xticks(xs)
ax.set_xticklabels([LAB[k] for k in arms], fontsize=7, rotation=20, ha="right")
ax.set_ylabel("Share of left-on events (%)")
ax.set_ylim(0, 108)
tidy(ax)
ax.legend(frameon=False, fontsize=6.8, loc="upper center", bbox_to_anchor=(0.5, 1.25), ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig4_paths_left.png"))
print("figures in", OUT)
