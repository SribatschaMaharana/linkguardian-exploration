#!/usr/bin/env python3
"""Report 7 analysis of the burst experiment (runs/r7/results/*.json, from r7_run_bursts.py).

Each base trace is one unit; every arm is compared with the same trace's base run (paired).
  - blocked: network blocked share of the year (% , time-weighted, from the .dat file)
  - q: per-pod blocked share (%), sum of pod shares / 24
  - indep_gap: measured blocked - 1 - prod(1 - q_i) from the same run (pods blocked at the same
    times make this negative)
Decision rules (3 points = threshold pre-registered in Report 5):
  raises blocking: 95% CI of the paired change vs. base AND vs. placebo above +3 points
  no effect:       95% CI of the paired change vs. base inside -3..+3 points
Writes runs/r7/r7_summary.csv, runs/r7/r7_stats.json
"""
import glob
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R7 = os.path.join(ROOT, "runs", "r7")
THRESH, B = 3.0, 10_000
rng = np.random.default_rng(77)
P = 24


def load():
    rows = []
    for f in sorted(glob.glob(os.path.join(R7, "results", "*.json"))):
        r = json.load(open(f))
        p = np.array(r["first_paths"])
        b = r.get("burst") or {}
        rows.append(dict(base=r["base"], arm=r["arm"], blocked=100 * r["dat_blocked"], log_blocked=100 * r["log_blocked"],
                         q=100 * sum(r["pod_share"].values()) / P, within_pred=100 * r["independent_prediction"],
                         max_stuck=r["max_stuck"], min_tor_paths=r["min_tor_paths"], last_time=r["last_time"],
                         skipped=r["skipped_events"], left_on=len(p), le96=int((p <= 96).sum()),
                         p97_144=int(((p > 96) & (p <= 144)).sum()), over144=int((p > 144).sum()),
                         moved=b.get("moved", 0), bursts=b.get("bursts", 0), secs=r["secs"]))
    df = pd.DataFrame(rows)
    df["indep_gap"] = df.blocked - df.within_pred
    return df


def boot(x, lo=2.5, hi=97.5):
    x = np.asarray(x)
    m = x[rng.integers(0, len(x), (B, len(x)))].mean(1)
    return [float(np.percentile(m, lo)), float(np.percentile(m, hi))]


def main():
    df = load()
    df.to_csv(os.path.join(R7, "r7_summary.csv"), index=False)
    w = {c: df.pivot(index="base", columns="arm", values=c) for c in ("blocked", "q", "indep_gap", "max_stuck")}
    st = {"n_runs": len(df), "all_full_year": bool((df.last_time >= 31881600).all()),
          "log_vs_dat_max_diff": float((df.blocked - df.log_blocked).abs().max()), "arms": {}}
    for arm in w["blocked"].columns:
        bl = w["blocked"][arm].dropna()
        rec = dict(n=len(bl), blocked_mean=float(bl.mean()), blocked_sd=float(bl.std(ddof=1)),
                   q_mean=float(w["q"][arm].mean()), max_stuck=int(w["max_stuck"][arm].max()),
                   indep_gap_mean=float(w["indep_gap"][arm].mean()), indep_gap_ci=boot(w["indep_gap"][arm].dropna()),
                   moved_mean=float(df[df.arm == arm].moved.mean()), bursts_mean=float(df[df.arm == arm].bursts.mean()))
        sub = df[df.arm == arm]
        rec["paths_split"] = dict(le96=int(sub.le96.sum()), p97_144=int(sub.p97_144.sum()), over144=int(sub.over144.sum()))
        if arm != "base":
            d = (w["blocked"][arm] - w["blocked"]["base"]).dropna()
            dq = (w["q"][arm] / w["q"]["base"]).dropna()
            rec.update(delta=float(d.mean()), delta_ci=boot(d), delta_ci90=boot(d, 5, 95),
                       q_ratio=float(dq.mean()), q_ratio_ci=boot(dq))
            if arm != "placebo_f26" and "placebo_f26" in w["blocked"]:
                dp = (w["blocked"][arm] - w["blocked"]["placebo_f26"]).dropna()
                rec.update(delta_vs_placebo=float(dp.mean()), delta_vs_placebo_ci=boot(dp))
            if rec["delta_ci"][0] > THRESH and rec.get("delta_vs_placebo_ci", [THRESH + 1])[0] > THRESH:
                rec["verdict"] = "raises blocking"
            elif -THRESH < rec["delta_ci"][0] and rec["delta_ci"][1] < THRESH:
                rec["verdict"] = "no effect"
            else:
                rec["verdict"] = "inconclusive"
        st["arms"][arm] = rec

    # dose-response: per-pod share against ToR pairs injected per pod-year (base = 0 pairs)
    dose = df[df.arm.isin(["base", "tor2_f02", "tor2_f05", "tor2_f10", "tor2_f26"])].copy()
    dose["pairs_per_pod"] = dose.bursts / P
    fit = np.polyfit(dose.pairs_per_pod, dose.q, 1)
    lin = dose[dose.arm.isin(["base", "tor2_f02", "tor2_f05"])]
    fit_low = np.polyfit(lin.pairs_per_pod, lin.q, 1)
    bs = []
    bases = dose.base.unique()
    for _ in range(2000):
        pick = rng.choice(bases, len(bases))
        s = pd.concat([lin[lin.base == b] for b in pick])
        bs.append(np.polyfit(s.pairs_per_pod, s.q, 1)[0])
    # blocked days per injected pair = slope (% of year per pair per pod) * 365 / 100
    st["dose"] = dict(slope_all=float(fit[0]), slope_low=float(fit_low[0]), slope_low_ci=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                      days_per_pair=float(fit_low[0] * 3.65), days_per_pair_ci=[float(np.percentile(bs, 2.5) * 3.65), float(np.percentile(bs, 97.5) * 3.65)],
                      points=dose.groupby("arm")[["pairs_per_pod", "q", "blocked"]].mean().to_dict("index"))
    json.dump(st, open(os.path.join(R7, "r7_stats.json"), "w"), indent=1)
    print(json.dumps(st, indent=1))


if __name__ == "__main__":
    main()
