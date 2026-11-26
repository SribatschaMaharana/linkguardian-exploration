#!/usr/bin/env python3
"""RQ1 analysis: summary statistics, independence test, crowding test, regression.

Reads runs/rq1/results/*.json (written by rq1_run_all.py) and writes
runs/rq1/rq1_summary.csv (one row per run), runs/rq1/rq1_setups.csv and runs/rq1/rq1_stats.json.
Each trace is one data point. Blocked share is time-weighted unless stated otherwise.
"""
import glob
import json
import os
import warnings

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RQ1 = os.path.join(ROOT, "runs", "rq1")
THRESH = 3.0  # points; spread between random 24-pod traces (set before the runs)
B = 10_000
rng = np.random.default_rng(590)


def load():
    rows = []
    for f in sorted(glob.glob(os.path.join(RQ1, "results", "*.json"))):
        r = json.load(open(f))
        p = np.array(r["first_paths"])
        rows.append(dict(name=r["name"], pods=r["pods"], mttf=r["mttf"], blocked=100 * r["dat_blocked"],
                         row_blocked=100 * r["row_blocked"], log_blocked=100 * r["log_blocked"],
                         within_run_pred=100 * r["independent_prediction"], pods_ever_blocked=r["pods_ever_blocked"],
                         max_stuck=r["max_stuck"], min_tor_paths=r["min_tor_paths"], last_time=r["last_time"],
                         secs=r.get("secs"), left_on_events=len(p), paths_over_144=int((p > 144).sum()),
                         paths_97_144=int(((p > 96) & (p <= 144)).sum()), paths_le_96=int((p <= 96).sum())))
    return pd.DataFrame(rows)


def ci(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def predict(u24, n):
    """Blocked share (%) at n pods if pods are independent, from mean unblocked fraction at 24 pods."""
    return 100 * (1 - np.mean(u24, axis=-1) ** (n / 24))


def main():
    df = load()
    df.to_csv(os.path.join(RQ1, "rq1_summary.csv"), index=False)
    g = df.groupby(["pods", "mttf"]).blocked
    setups = pd.DataFrame({"n": g.size(), "mean": g.mean(), "sd": g.std(), "min": g.min(), "max": g.max(),
                           "row_mean": df.groupby(["pods", "mttf"]).row_blocked.mean(),
                           "max_stuck": df.groupby(["pods", "mttf"]).max_stuck.max()}).reset_index()
    setups.to_csv(os.path.join(RQ1, "rq1_setups.csv"), index=False)
    stats = {"setups": setups.to_dict("records")}

    base = df.query("pods == 24 and mttf == 10000").blocked.values
    u24 = 1 - base / 100
    stats["base_24"] = dict(n=len(base), mean=base.mean(), sd=base.std(ddof=1))

    # Independence: measured minus predicted at each larger size, bootstrapping both sizes' traces
    ind = {}
    for n in (48, 96, 144, 261):
        m = df.query("pods == @n and mttf == 10000").blocked.values
        if len(m) == 0:
            continue
        band = [float(100 * (1 - u ** (n / 24))) for u in (u24.max(), u24.min())]
        pred = float(predict(u24, n))
        bs_u = u24[rng.integers(0, len(u24), (B, len(u24)))]
        bs_m = m[rng.integers(0, len(m), (B, len(m)))].mean(axis=1)
        gap = bs_m - predict(bs_u, n)
        g_obs, g_ci = float(m.mean() - pred), ci(gap)
        if g_ci[0] <= 0 <= g_ci[1] or abs(g_obs) < THRESH:
            verdict = "supported"
        elif abs(g_obs) > THRESH:
            verdict = "falsified"
        else:
            verdict = "inconclusive"
        ind[n] = dict(n_traces=len(m), measured=float(m.mean()), measured_sd=float(m.std(ddof=1)) if len(m) > 1 else None,
                      predicted=pred, band_per_trace=band, gap=g_obs, gap_ci=g_ci, verdict=verdict)
    stats["independence"] = ind

    # Within-run check: network share vs 1 - prod(1 - per-pod share) from the same run
    df["within_gap"] = df.blocked - df.within_run_pred
    stats["within_run"] = df.groupby("pods").within_gap.agg(["mean", "min", "max"]).reset_index().to_dict("records")

    # Crowding vs total failures: 24 pods @ 5,000 h minus 48 pods @ 10,000 h
    a = df.query("pods == 24 and mttf == 5000").blocked.values
    b = df.query("pods == 48 and mttf == 10000").blocked.values
    if len(a) and len(b):
        d = a[rng.integers(0, len(a), (B, len(a)))].mean(1) - b[rng.integers(0, len(b), (B, len(b)))].mean(1)
        lo, hi = ci(d)
        stats["crowding"] = dict(a_mean=float(a.mean()), a_sd=float(a.std(ddof=1)), b_mean=float(b.mean()),
                                 b_sd=float(b.std(ddof=1)), diff=float(a.mean() - b.mean()), diff_ci=[lo, hi],
                                 crowding="supported" if lo > THRESH else ("falsified" if hi <= THRESH else "inconclusive"),
                                 total_only="supported" if (lo >= -THRESH and hi <= THRESH)
                                 else ("falsified" if (lo > THRESH or hi < -THRESH) else "inconclusive"))

    # Regression on the blocking rate -ln(1 - share), which adds up across independent pods
    t = df.query("mttf == 10000").copy()
    t["rate"] = -np.log(1 - t.blocked / 100)
    x, y = np.log(t.pods.values), np.log(t.rate.values)
    slope, icpt = np.polyfit(x, y, 1)
    bs = []
    warnings.simplefilter("ignore")  # a resample can draw a single size; its slope is noise either way
    for _ in range(2000):
        i = rng.integers(0, len(x), len(x))
        if len(set(x[i])) < 2:
            continue
        bs.append(np.polyfit(x[i], y[i], 1)[0])
    stats["regression_pods"] = dict(slope=float(slope), slope_ci=ci(bs), n=len(x))
    if len(a):
        r5, r10 = -np.log(1 - a / 100), -np.log(1 - base / 100)
        bs = [np.log(r5[rng.integers(0, len(r5), len(r5))].mean() / r10[rng.integers(0, len(r10), len(r10))].mean())
              / np.log(2) for _ in range(B)]
        stats["regression_mttf"] = dict(exponent=float(np.log(r5.mean() / r10.mean()) / np.log(2)), exponent_ci=ci(bs))

    # Mechanism: paths left at the ToR when a link is first left on
    m = df.groupby(["pods", "mttf"])[["left_on_events", "paths_over_144", "paths_97_144", "paths_le_96"]].sum()
    stats["paths_left"] = m.reset_index().to_dict("records")

    json.dump(stats, open(os.path.join(RQ1, "rq1_stats.json"), "w"), indent=1, default=float)
    print(setups.round(2).to_string(index=False))
    print(json.dumps({k: v for k, v in stats.items() if k != "setups"}, indent=1, default=float))


if __name__ == "__main__":
    main()
