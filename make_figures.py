#!/usr/bin/env python3
"""Make the report figures from runs/sweep/summary.csv and the .dat files. Output goes to figures/."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FixedLocator, NullLocator

from compare import YEAR_END, YEAR_START, load

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWEEP = os.path.join(ROOT, "runs", "sweep")
FIGS = os.path.join(ROOT, "figures")
os.makedirs(FIGS, exist_ok=True)

BLUE, ORANGE, AQUA, GRAY, INK = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984", "#2b2b29"
plt.rcParams.update({
    "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": GRAY, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.6, "axes.axisbelow": True,
})

LOSS = {1e-2: "1 in 100", 1e-5: "1 in 100,000", 1e-8: "1 in 100 million", 1e-11: "1 in 100 billion",
        1e-14: "≈ 0"}


def ticks(axis, labels):
    axis.set_major_locator(FixedLocator(list(labels)))
    axis.set_minor_locator(NullLocator())
    axis.set_ticklabels(list(labels.values()))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, name), dpi=200)
    plt.close(fig)


df = pd.read_csv(os.path.join(SWEEP, "summary.csv"))
df["factor"] = 10 ** df.log10_ratio_of_mean_penalty
paper = pd.read_csv(os.path.join(ROOT, "runs", "paper50", "summary_paper_fbfabric100k_c50.csv")).iloc[0]
partial = "p24_mttf2500_s1"  # its c=75 runs stopped at day 28

# fig 1: loss reduction and how often LG matters
full = df[df.deploy == 100].copy()
full = full[~((full.trace == "p24_mttf10k_s1") & full.c.between(55, 70))]  # these are in fig 3
names = {"p24_mttf10k_s1": "24 pods, run 1", "p24_mttf10k_s2": "24 pods, run 2",
         "p24_mttf10k_s3": "24 pods, run 3", "p24_mttf2500_s1": "24 pods, 4× more failures",
         "p48_mttf10k_s1": "48 pods"}
labels = [names[t] + ("*" if (t == partial and c == 75) else "") for t, c in zip(full.trace, full.c)]
labels.insert(0, "261 pods (paper size)")
helps = np.r_[1 - paper["frac_gain_le_1.01"], 1 - full["frac_gain_le_1.01"]] * 100
factor = np.r_[10 ** paper.log10_ratio_of_mean_penalty, full.factor]
cs = np.r_[50, full.c]
colors = [BLUE if c == 50 else ORANGE for c in cs]
y = np.arange(len(labels))[::-1]

fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 3.6), sharey=True)
a1.barh(y, factor, color=colors, height=0.7)
a1.set_xscale("log")
a1.set_xlim(1, 3e6)
ticks(a1.xaxis, {1: "1×", 1e2: "100×", 1e4: "10,000×", 1e6: "1M×"})
a1.set_xlabel("How much less loss with LinkGuardian")
for yi, v in zip(y, factor):
    a1.text(v * 1.4, yi, f"{v / 1000:,.0f}k×", va="center", fontsize=7, color=INK)
a2.barh(y, helps, color=colors, height=0.7)
a2.set_xlabel("% of the year LinkGuardian\nmakes any difference")
a2.set_xlim(0, 100)
for yi, v in zip(y, helps):
    a2.text(min(v + 1.5, 88), yi, f"{v:.0f}%", va="center", fontsize=7,
            color="white" if v > 90 else INK)
a1.set_yticks(y, labels)
a1.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
          labels=["c = 50%", "c = 75%"], loc="upper center", bbox_to_anchor=(1.05, 1.12), ncol=2,
          fontsize=7, frameon=False)
save(fig, "fig1_loss_reduction_and_frequency.png")

# fig 4: partial deployment
dep = df[(df.trace == "p24_mttf10k_s1") & (df.c == 75)].sort_values("deploy")
x = np.r_[0, dep.deploy]
v = np.r_[1, dep.factor]
fig, ax = plt.subplots(figsize=(4.6, 3.0))
ax.plot(x, v, color=BLUE, lw=2, marker="o", ms=6, zorder=3)
ax.set_yscale("log")
ax.set_ylim(0.7, 3e6)
ticks(ax.yaxis, {1: "1× (no help)", 1e2: "100×", 1e4: "10,000×", 1e6: "1 million×"})
for xi, vi in zip(x[1:], v[1:]):
    ax.annotate(f"{vi:.1f}×" if vi < 10 else f"{vi / 1000:,.0f},000×", (xi, vi), textcoords="offset points",
                xytext=(0, 12) if vi < 10 else (-8, 4), ha="center" if vi < 10 else "right", fontsize=7, color=INK)
ax.set_xlabel("% of pods running LinkGuardian")
ax.set_ylabel("How much less loss")
ax.set_xticks([0, 25, 50, 75, 100])
save(fig, "fig4_partial_deployment.png")

# fig 3: capacity constraint sweep
cs_ = df[(df.trace == "p24_mttf10k_s1") & (df.deploy == 100)].sort_values("c")
fig, ax = plt.subplots(figsize=(4.6, 3.0))
ax.step(cs_.c, cs_.frac_time_corrupting_link_active_co * 100, where="post", color=ORANGE, lw=2)
ax.plot(cs_.c, cs_.frac_time_corrupting_link_active_co * 100, "o", color=ORANGE, ms=6)
ax.text(62.5, 33, "55% to 70% all give\nexactly the same result", ha="center", fontsize=7, color=INK)
ax.set_xlabel("Capacity constraint c (% of paths each ToR must keep)")
ax.set_ylabel("% of the year a bad link\nis stuck in service")
ax.set_ylim(0, 105)
save(fig, "fig3_capacity_steps.png")


# fig 2: loss over one year
def series(tag):
    d = load(os.path.join(SWEEP, "out", tag, f"{tag}.dat"))
    d = d[(d.time >= YEAR_START) & (d.time <= YEAR_END)]
    return d.time / 86400, d.total_effective_penalty


fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.4), sharex=True, sharey=True)
for ax, c in zip(axes, (50, 75)):
    for sol, col, lab in (("corropt", ORANGE, "CorrOpt only"), ("lgcorropt", BLUE, "LinkGuardian + CorrOpt")):
        t, p = series(f"p24_mttf10k_s1-{sol}_{c}")
        ax.step(t, p, where="post", color=col, lw=0.9, label=lab)
    ax.set_yscale("log")
    ticks(ax.yaxis, LOSS)
    ax.set_title(f"c = {c}%", fontsize=9, loc="left", color=INK)
axes[0].legend(fontsize=7, frameon=False, loc="upper right", ncol=2)
fig.supylabel("Packets lost (summed over bad links)", fontsize=9, color=INK)
axes[1].set_xlabel("Day of the simulated year")
save(fig, "fig2_loss_over_year.png")


# fig S1: distribution of the gain
def gains(tag, c):
    co = load(os.path.join(SWEEP, "out", f"{tag}-corropt_{c}", f"{tag}-corropt_{c}.dat"))
    lg = load(os.path.join(SWEEP, "out", f"{tag}-lgcorropt_{c}", f"{tag}-lgcorropt_{c}.dat"))
    m = (co.time >= YEAR_START) & (co.time <= YEAR_END)
    return np.sort((co.total_effective_penalty / lg.total_effective_penalty)[m].values)


fig, ax = plt.subplots(figsize=(4.8, 3.1))
for tag, c, col, lab in (("p24_mttf10k_s1", 50, BLUE, "24 pods, c = 50%"), ("p48_mttf10k_s1", 50, AQUA, "48 pods, c = 50%"),
                         ("p24_mttf10k_s1", 75, ORANGE, "24 pods, c = 75%")):
    g = gains(tag, c)
    ax.step(g, np.arange(1, len(g) + 1) / len(g) * 100, color=col, lw=2, label=lab)
ax.set_xscale("log")
ticks(ax.xaxis, {1: "1×\n(no effect)", 1e2: "100×", 1e4: "10,000×", 1e6: "1,000,000×"})
ax.set_xlabel("Gain (CorrOpt loss ÷ loss with LinkGuardian)")
ax.set_ylabel("% of the year with gain ≤ x")
ax.legend(fontsize=7, frameon=False, loc="center left")
save(fig, "figS1_gain_distribution.png")
print("wrote", sorted(os.listdir(FIGS)))
