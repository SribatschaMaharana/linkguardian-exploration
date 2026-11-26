#!/usr/bin/env python3
"""RQ1 figures from runs/rq1/rq1_summary.csv and rq1_stats.json (run rq1_analyze.py first)."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RQ1 = os.path.join(ROOT, "runs", "rq1")
OUT = os.path.join(ROOT, "runs", "rq1", "figs")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, AQUA, INK, GREY, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e6e5e0"

df = pd.read_csv(os.path.join(RQ1, "rq1_summary.csv"))
st = json.load(open(os.path.join(RQ1, "rq1_stats.json")))
rng = np.random.default_rng(1)
plt.rcParams.update({"font.size": 9, "font.family": "serif"})


def tidy(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


# Figure 1: blocked share vs pods, every trace a point, with the independence prediction
t = df.query("mttf == 10000")
u24 = 1 - t.query("pods == 24").blocked.values / 100
pods = np.arange(24, 262)
curves = np.array([100 * (1 - u ** (pods / 24)) for u in u24])
fig, ax = plt.subplots(figsize=(5.4, 2.9), dpi=300)
ax.fill_between(pods, curves.min(0), curves.max(0), color=BLUE, alpha=0.2, linewidth=0,
                label="Predicted if pods are independent (range over 24-pod traces)")
ax.plot(pods, 100 * (1 - u24.mean() ** (pods / 24)), color=BLUE, linewidth=1.5)
x = t.pods.values * np.exp(rng.uniform(-0.03, 0.03, len(t)))
ax.scatter(x, t.blocked, s=14, color=INK, alpha=0.75, linewidths=0, zorder=3, label="Measured, one point per trace")
m = t.groupby("pods").blocked.mean()
ax.scatter(m.index, m.values, s=70, marker="_", color=ORANGE, linewidths=2, zorder=4, label="Mean of traces")
ax.set_xlabel("Number of pods")
ax.set_ylabel("Blocked share of the year (%)")
ax.set_xlim(0, 272)
ax.set_ylim(0, max(85, t.blocked.max() + 5))
ax.set_xticks([24, 48, 96, 144, 261])
tidy(ax)
ax.legend(frameon=False, loc="upper left", fontsize=7)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig1_blocked_vs_pods.png"))

# Figure 2: same failures per year, crowded (24 pods @ 5,000 h) vs spread out (48 pods @ 10,000 h)
groups = [("24 pods\nMTTF 10,000 h", "pods == 24 and mttf == 10000", GREY),
          ("48 pods\nMTTF 10,000 h", "pods == 48 and mttf == 10000", BLUE),
          ("24 pods\nMTTF 5,000 h", "pods == 24 and mttf == 5000", ORANGE)]
fig, ax = plt.subplots(figsize=(4.4, 2.8), dpi=300)
for i, (lab, q, c) in enumerate(groups):
    v = df.query(q).blocked.values
    if len(v) == 0:
        continue
    ax.scatter(i + rng.uniform(-0.12, 0.12, len(v)), v, s=16, color=c, alpha=0.8, linewidths=0, zorder=3)
    ax.plot([i - 0.25, i + 0.25], [v.mean()] * 2, color=INK, linewidth=1.5, zorder=4)
    ax.text(i + 0.3, v.mean(), f"{v.mean():.1f}%", va="center", fontsize=7.5, color=INK)
ax.set_xticks(range(len(groups)))
ax.set_xticklabels([g[0] for g in groups], fontsize=7.5)
ax.set_xlim(-0.5, 2.8)
ax.set_ylabel("Blocked share of the year (%)")
ax.set_ylim(0, None)
tidy(ax)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig2_crowding.png"))

# Figure 3: paths the blocking ToR still had when a link was first left on
p = pd.DataFrame(st["paths_left"])
p["label"] = p.apply(lambda r: f"{int(r.pods)} pods" + ("\n@5,000 h" if r.mttf == 5000 else ""), axis=1)
p = p.sort_values(["mttf", "pods"], ascending=[False, True])
a = 100 * p.paths_97_144 / p.left_on_events
b = 100 * p.paths_le_96 / p.left_on_events
fig, ax = plt.subplots(figsize=(5.0, 2.6), dpi=300)
xs = np.arange(len(p))
ax.bar(xs, a, width=0.6, color=BLUE, label="97–144 paths (one uplink down + spine links)", edgecolor="white", linewidth=1)
ax.bar(xs, b, width=0.6, bottom=a, color=ORANGE, label="96 (already at the limit)", edgecolor="white", linewidth=1)
for xi, ai in zip(xs, a):
    ax.text(xi, ai / 2, f"{ai:.0f}%", ha="center", va="center", fontsize=7, color="white")
ax.set_xticks(xs)
ax.set_xticklabels(p.label, fontsize=7.5)
ax.set_ylabel("Share of left-on events (%)")
ax.set_ylim(0, 100)
tidy(ax)
ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, 1.22), ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig3_paths_left.png"))
print("figures in", OUT)
