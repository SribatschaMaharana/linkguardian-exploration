#!/usr/bin/env python3
"""Report 7, Figure 1: one pod, and how CorrOpt gets blocked (normal overlap vs. a two-uplink burst)."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Project Report 7", "figs", "fig0_blocking.png")
BLUE, ORANGE, RED, INK, GREY, LIGHT = "#257de0", "#f47230", "#d63a3a", "#191919", "#9a9a9a", "#eef4fc"
plt.rcParams.update({"font.size": 8, "font.family": "serif"})


def pod(ax, title, dead_up, stuck_up, dead_spine, notes, burst=False):
    fab_x = [1, 3, 5, 7]
    tor_x = [1.6, 4, 6.4]
    # spine links: 3 drawn per fabric switch to suggest the 48
    for i, fx in enumerate(fab_x):
        for j, dx in enumerate((-0.35, 0, 0.35)):
            dead = (i, j) in dead_spine
            ax.plot([fx, fx + dx], [2, 2.9], color=RED if dead else GREY, linewidth=2 if dead else 0.9,
                    linestyle="--" if dead else "-", zorder=1)
            if dead:
                ax.text(fx + dx + 0.12, 2.6, "×", color=RED, fontsize=11, fontweight="bold", va="center")
    ax.text(4, 3.12, "spine switches (48 links up from each fabric switch)", ha="center", fontsize=7, color=INK)
    for i, fx in enumerate(fab_x):
        ax.add_patch(plt.Rectangle((fx - 0.45, 1.75), 0.9, 0.42, color=LIGHT, ec=BLUE, lw=1, zorder=2))
        ax.text(fx, 1.96, f"F{i + 1}", ha="center", va="center", fontsize=7.5, zorder=3)
    for t, tx in enumerate(tor_x):
        for i, fx in enumerate(fab_x):
            key = (t, i)
            if key in dead_up:
                c, lw, ls = RED, 2, "--"
            elif key in stuck_up:
                c, lw, ls = ORANGE, 2.4, "-"
            else:
                c, lw, ls = GREY if t else INK, 0.8 if t else 1.1, "-"
            ax.plot([tx, fx], [0.42, 1.75], color=c, linewidth=lw, linestyle=ls, zorder=1)
        ax.add_patch(plt.Rectangle((tx - 0.55, 0.0), 1.1, 0.42, color="white", ec=INK, lw=1.2 if t == 0 else 0.7, zorder=2))
        ax.text(tx, 0.21, "ToR A" if t == 0 else "ToR", ha="center", va="center", fontsize=7.5, zorder=3,
                fontweight="bold" if t == 0 else "normal")
    if burst:
        ax.add_patch(matplotlib.patches.Ellipse((1.75, 0.95), 1.5, 0.42, fill=False, ec=RED, lw=1.1, ls=":", zorder=4))
        ax.text(0.45, 0.95, "one\nfault", color=RED, fontsize=7, va="center", ha="center")
    ax.text(7.3, 0.21, "… 48 ToRs", fontsize=7, va="center", color=INK)
    ax.set_title(title, fontsize=8.5, loc="left")
    for k, (y, s, c) in enumerate(notes):
        ax.text(8.75, y, s, fontsize=7, color=c, va="top")
    ax.set_xlim(0.3, 13.6)
    ax.set_ylim(-0.15, 3.3)
    ax.axis("off")


fig, (a, b) = plt.subplots(2, 1, figsize=(6.3, 4.1), dpi=300)
pod(a, "(a) Normal case: three separate failures overlap in one pod",
    dead_up={(0, 0)}, stuck_up={(0, 1)}, dead_spine={(2, 1)},
    notes=[(3.0, "1. ToR A’s uplink to F1 fails and is turned off:\n    192 → 144 paths.", INK),
           (2.05, "2. A spine link above F3 fails and is turned off:\n    ToR A now has 143 paths.", INK),
           (1.1, "3. ToR A’s uplink to F2 fails. Turning it off\n    would leave 95 < 96, so CorrOpt must\n    leave it on: blocked.", ORANGE)])
pod(b, "(b) Two-uplink burst: one fault hits two of ToR A’s uplinks at once",
    dead_up={(0, 0)}, stuck_up={(0, 1)}, dead_spine={(2, 1)},
    notes=[(3.0, "1. A spine link above F3 is already down,\n    as it often is somewhere in the pod.", INK),
           (2.05, "2. One fault makes ToR A’s uplinks to F1 and\n    F2 corrupt together. The first is turned off.", INK),
           (1.1, "3. The second is left on at once: blocked,\n    without waiting for a rare third failure.", ORANGE)],
    burst=True)
fig.tight_layout(h_pad=0.6)
fig.savefig(OUT)
print("wrote", OUT)
