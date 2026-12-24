#!/usr/bin/env python3
"""Report 8 v1.2 Figure 5: the Report 7 burst figure redrawn shorter with larger labels (same data).
Inputs: runs/r7/r7_summary.csv, runs/r7/r7_stats.json. Output: Project Report 8/figs/burst_effects_v1_2.png"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S7 = json.load(open(os.path.join(ROOT, "runs", "r7", "r7_stats.json")))["arms"]
piv = pd.read_csv(os.path.join(ROOT, "runs", "r7", "r7_summary.csv")).pivot(index="base", columns="arm", values="blocked")
BLUE, ORANGE, INK, GREY, GRID = "#257de0", "#f47230", "#191919", "#8a8a8a", "#e6e5e0"
plt.rcParams.update({"font.size": 9, "font.family": "serif"})
rng = np.random.default_rng(1)
ORDER = [("placebo_f26", "Placebo, 26%"), ("fabspine4_f26", "Fabric switch, spine side, 26%"),
         ("fabup4_f26", "Fabric switch, ToR side, 26%"), ("xpod8_f26", "Spine switch, 26%"),
         ("tor2_f02", "One ToR, 2 uplinks, 2%"), ("tor2_f05", "One ToR, 2 uplinks, 5%"),
         ("tor2_f10", "One ToR, 2 uplinks, 10%"), ("tor2_f26", "One ToR, 2 uplinks, 26%"),
         ("tor4_f26", "One ToR, all 4 uplinks, 26%")]
fig, ax = plt.subplots(figsize=(5.5, 2.5), dpi=300)
ax.axvspan(-3, 3, color=GREY, alpha=0.2, linewidth=0)
ax.axvline(0, color=GREY, linewidth=0.8)
for i, (arm, lab) in enumerate(ORDER):
    y = len(ORDER) - 1 - i
    d = (piv[arm] - piv["base"]).dropna().values
    st = S7[arm]
    c = ORANGE if arm.startswith("tor") else GREY if arm.startswith("placebo") else BLUE
    ax.scatter(d, y + rng.uniform(-0.17, 0.17, len(d)), s=9, color=c, alpha=0.45, linewidths=0, zorder=2)
    ax.errorbar(st["delta"], y, xerr=[[st["delta"] - st["delta_ci"][0]], [st["delta_ci"][1] - st["delta"]]], fmt="o",
                color=INK, markersize=4, elinewidth=1.3, capsize=0, zorder=4)
    ax.annotate(f"{st['delta']:+.1f}".replace("-", "−"), (max(st["delta_ci"][1], d.max()), y), xytext=(5, 0),
                textcoords="offset points", va="center", fontsize=8.5, color=INK)
ax.set_yticks(range(len(ORDER)))
ax.set_yticklabels([o[1] for o in ORDER][::-1], fontsize=8.5)
ax.set_xlim(-8, 94)
ax.set_xlabel("Change in blocked share (% of the year)")
ax.grid(axis="x", color=GRID, linewidth=0.6)
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "Project Report 8", "figs", "burst_effects_v1_2.png"))
