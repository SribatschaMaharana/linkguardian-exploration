#!/usr/bin/env python3
"""Report 8 figures that are new or combined. The rest are copied from Report 7.
Run with .venv-lg/bin/python from anywhere. Output: Project Report 8/figs/"""
import json
import os
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FixedLocator, NullLocator

from compare import YEAR_END, YEAR_START, load

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RQ1 = os.path.join(ROOT, "runs", "rq1")
SWEEP = os.path.join(ROOT, "runs", "sweep", "out")
OUT = os.path.join(ROOT, "Project Report 8", "figs")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, INK, GREY, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e5e0"
plt.rcParams.update({"font.size": 9, "font.family": "serif"})
rng = np.random.default_rng(1)


def tidy(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


# one year of loss, c = 50% vs 75% (24 pods, first trace)
LOSS = {1e-2: "1 in 100", 1e-5: "1 in 100,000", 1e-8: "1 in 100 million", 1e-11: "1 in 100 billion", 1e-14: "no loss"}
fig, axes = plt.subplots(2, 1, figsize=(6.4, 3.7), dpi=300, sharex=True, sharey=True)
for ax, c in zip(axes, (50, 75)):
    for sol, col, lab in (("corropt", ORANGE, "CorrOpt only"), ("lgcorropt", BLUE, "LinkGuardian + CorrOpt")):
        tag = f"p24_mttf10k_s1-{sol}_{c}"
        d = load(os.path.join(SWEEP, tag, f"{tag}.dat"))
        d = d[(d.time >= YEAR_START) & (d.time <= YEAR_END)]
        ax.step((d.time - YEAR_START) / 86400, d.total_effective_penalty, where="post", color=col, lw=0.8, label=lab)
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator(list(LOSS)))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_yticklabels(list(LOSS.values()), fontsize=7.5)
    ax.set_title(f"c = {c}%", fontsize=9, loc="left")
    tidy(ax)
axes[0].legend(fontsize=7, frameon=False, loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2)
axes[1].set_xlabel("Day of the simulated year")
fig.supylabel("Total penalty (summed loss rates)", fontsize=9)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "loss_over_year.png"))

# (a) blocked share vs size with the independence prediction; (b) same failures per year, two layouts
df = pd.read_csv(os.path.join(RQ1, "rq1_summary.csv"))
t = df.query("mttf == 10000")
u24 = 1 - t.query("pods == 24").blocked.values / 100
pods = np.arange(24, 262)
curves = np.array([100 * (1 - u ** (pods / 24)) for u in u24])
fig, (a, b) = plt.subplots(1, 2, figsize=(6.8, 3.1), dpi=300, gridspec_kw={"width_ratios": [1.45, 1]})
a.fill_between(pods, curves.min(0), curves.max(0), color=BLUE, alpha=0.2, linewidth=0,
               label="Range over single 24-pod traces")
a.plot(pods, 100 * (1 - u24.mean() ** (pods / 24)), color=BLUE, linewidth=1.5, label="Predicted if pods are independent")
a.scatter(t.pods.values * np.exp(rng.uniform(-0.03, 0.03, len(t))), t.blocked, s=12, color=INK, alpha=0.7,
          linewidths=0, zorder=3, label="Measured, one point per trace")
m = t.groupby("pods").blocked.mean()
a.scatter(m.index, m.values, s=70, marker="_", color=ORANGE, linewidths=2, zorder=4, label="Mean of traces")
a.set_xlabel("Number of pods")
a.set_ylabel("Blocked share of the year (%)")
a.set_xlim(0, 272)
a.set_ylim(0, 105)
a.set_yticks([0, 20, 40, 60, 80])
a.set_xticks([24, 48, 96, 144, 261])
a.legend(frameon=False, loc="upper left", fontsize=6.5)
a.set_title("(a) Changing the size", fontsize=9, loc="left")
tidy(a)
for i, (lab, q, c) in enumerate([("24 pods\n10,000 h", "pods == 24 and mttf == 10000", GREY),
                                 ("48 pods\n10,000 h", "pods == 48 and mttf == 10000", BLUE),
                                 ("24 pods\n5,000 h", "pods == 24 and mttf == 5000", ORANGE)]):
    v = df.query(q).blocked.values
    b.scatter(i + rng.uniform(-0.12, 0.12, len(v)), v, s=14, color=c, alpha=0.8, linewidths=0, zorder=3)
    b.plot([i - 0.22, i + 0.22], [v.mean()] * 2, color=INK, linewidth=1.5, zorder=4)
    b.text(i, v.max() + 2, f"{v.mean():.1f}%", ha="center", fontsize=7.5, color=INK)
b.set_xticks(range(3))
b.set_xticklabels(["24 pods\n10,000 h", "48 pods\n10,000 h", "24 pods\n5,000 h"], fontsize=7.5)
b.set_xlim(-0.5, 2.5)
b.set_ylim(0, 58)
b.set_title("(b) Changing the failure rate", fontsize=9, loc="left")
tidy(b)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "size_and_rate.png"))

# capacity-constraint steps, weighted by time (24 pods, first trace)
cs, share = (50, 55, 60, 65, 70, 75), []
for c in cs:
    tag = f"p24_mttf10k_s1-corropt_{c}"
    d = load(os.path.join(SWEEP, tag, f"{tag}.dat"))
    ti = np.clip(d.time.values, YEAR_START, YEAR_END)
    w = np.diff(np.append(ti, YEAR_END))
    share.append(100 * w[d.curr_corrupting_links.values > 0].sum() / (YEAR_END - YEAR_START))
print(dict(zip(cs, np.round(share, 2))))
fig, ax = plt.subplots(figsize=(4.4, 2.4), dpi=300)
ax.plot(cs, share, "o", color=ORANGE, ms=6)
for c, s in zip(cs, share):
    ax.text(c, s + 4, f"{s:.1f}%", ha="center", fontsize=7.5, color=INK)
ax.set_xlabel("Capacity constraint c (% of paths each ToR must keep)")
ax.set_ylabel("Blocked share (%)")
ax.set_ylim(0, 115)
ax.set_xlim(47.5, 77.5)
ax.set_yticks([0, 25, 50, 75, 100])
tidy(ax)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "capacity_steps.png"))

for f in ("fig0_blocking.png", "fig1_per_pod.png", "fig2_burst_effects.png", "fig3_dose.png", "fig4_paths_left.png"):
    shutil.copy(os.path.join(ROOT, "Project Report 7", "figs", f), OUT)
print("figures in", OUT)
