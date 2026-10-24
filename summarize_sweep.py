#!/usr/bin/env python3
"""Run compare.py on every CorrOpt / LG+CorrOpt pair and write runs/sweep/summary.csv."""
import glob
import os
import re
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "runs", "sweep", "out")
PY = os.path.join(ROOT, ".venv-lg", "bin", "python")
COMPARE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare.py")
FIGS = os.path.join(ROOT, "runs", "sweep", "figs")
os.makedirs(FIGS, exist_ok=True)

rows = []
for co_dir in sorted(glob.glob(os.path.join(OUT, "*-corropt_*"))):
    tag = os.path.basename(co_dir)                     # e.g. p24_mttf10k_s1-corropt_50
    trace, rest = tag.split("-corropt_")
    c = rest
    co_dat = glob.glob(os.path.join(co_dir, "*.dat"))
    for lg_dir in sorted(glob.glob(os.path.join(OUT, f"{trace}-lgcorropt*_{c}"))):
        lg_dat = glob.glob(os.path.join(lg_dir, "*.dat"))
        if not co_dat or not lg_dat:
            continue
        label = os.path.basename(lg_dir).replace("lgcorropt", "vs")
        subprocess.run([PY, COMPARE, co_dat[0], lg_dat[0], label, FIGS], check=True,
                       stdout=subprocess.DEVNULL)
        s = pd.read_csv(os.path.join(FIGS, f"summary_{label}.csv")).iloc[0].to_dict()
        s.update({"trace": trace, "c": int(c),
                  "deploy": int(m.group(1)) if (m := re.search(r"-dep(\d+)_", lg_dir)) else 100})
        rows.append(s)

df = pd.DataFrame(rows)
cols = ["trace", "c", "deploy", "frac_gain_le_1.01", "gain_p50", "gain_p90", "log10_ratio_of_mean_penalty",
        "frac_time_corrupting_link_active_co", "max_concurrent_active_corrupting_co",
        "dcap_max", "min_paths_per_tor_co", "max_lg_ports_per_pipe"]
df = df[cols].sort_values(["c", "trace", "deploy"])
df.to_csv(os.path.join(ROOT, "runs", "sweep", "summary.csv"), index=False)
pd.set_option("display.width", 250)
print(df.to_string(index=False, float_format=lambda x: f"{x:.3g}"))

# overview plot
fig, ax = plt.subplots(figsize=(8, 3.8))
labels = [f"{t}\nc={c}" + (f"\ndep{d}" if d != 100 else "") for t, c, d in zip(df.trace, df.c, df.deploy)]
colors = ["tab:blue" if c == 50 else "tab:orange" for c in df.c]
ax.bar(range(len(df)), df.log10_ratio_of_mean_penalty, color=colors)
ax.set_xticks(range(len(df))); ax.set_xticklabels(labels, fontsize=6, rotation=60, ha="right")
ax.set_ylabel("log10(mean penalty CorrOpt / LG+CorrOpt)")
ax.set_title("Penalty reduction from adding LinkGuardian (blue c=50%, orange c=75%)")
fig.tight_layout(); fig.savefig(os.path.join(FIGS, "overview_penalty_reduction.png"), dpi=120)
print("figs in", FIGS)
