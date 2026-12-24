#!/usr/bin/env python3
"""Report 7: re-analyse the Report 6 RQ1 runs with the per-pod blocked share as the unit.

q = share of the year a single pod has at least one corrupting link left on (from pod_share in
runs/rq1/results/*.json, written by rq1_per_pod_blocked.py). If pods are independent and identical,
the network blocked share at N pods is 1 - (1 - q)^N and q does not depend on N.

Tests:
  1. Does q change with network size? Bootstrap (traces resampled within each size) of the OLS slope
     of per-run mean q on log2(pods), and of q(N) - q(24).
  2. Pooled q from all sizes -> predicted network blocked share at each size vs measured (bootstrap CI).
  3. Spread check: if pods are independent, the run-to-run variance of a run's mean q should be
     (variance between pods) / N. Ratio near 1 means no shared, network-wide variation.
Writes runs/rq1/rq1_per_pod_stats.json
"""
import glob
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RQ1 = os.path.join(ROOT, "runs", "rq1")
B = 10_000
rng = np.random.default_rng(7)


def load(mttf=10000):
    runs = {}
    for f in sorted(glob.glob(os.path.join(RQ1, "results", "*.json"))):
        r = json.load(open(f))
        if r["mttf"] != mttf:
            continue
        q = np.zeros(r["pods"])
        for k, v in r["pod_share"].items():
            q[int(k)] = v
        runs.setdefault(r["pods"], []).append(dict(name=r["name"], q=q, blocked=r["dat_blocked"]))
    return runs


def ci(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def slope(sizes, qs):
    x = np.log2(sizes)
    return np.polyfit(x, qs, 1)[0]


def main():
    out = {}
    for mttf in (10000, 5000):
        runs = load(mttf)
        sizes = sorted(runs)
        per = {n: np.array([r["q"].mean() for r in runs[n]]) * 100 for n in sizes}
        meas = {n: np.array([r["blocked"] for r in runs[n]]) * 100 for n in sizes}
        res = {"by_size": {}}
        for n in sizes:
            allq = np.concatenate([r["q"] for r in runs[n]]) * 100
            pod_var = np.mean([r["q"].var(ddof=1) for r in runs[n]]) * 1e4  # (%)^2, between pods within a run
            run_var = per[n].var(ddof=1) if len(per[n]) > 1 else float("nan")
            res["by_size"][n] = dict(
                traces=len(per[n]), pods_total=int(allq.size), q_mean=float(per[n].mean()),
                q_sd_runs=float(per[n].std(ddof=1)) if len(per[n]) > 1 else None,
                q_ci=ci(per[n][rng.integers(0, len(per[n]), (B, len(per[n])))].mean(1)),
                share_pods_ever_blocked=float((allq > 0).mean()),
                own_q_prediction=float(100 * (1 - (1 - per[n].mean() / 100) ** n)),
                measured=float(meas[n].mean()),
                variance_ratio=float(run_var / (pod_var / n)) if len(per[n]) > 1 else None)
        if len(sizes) > 1:
            # 1. trend of q with size
            xs = np.concatenate([[n] * len(per[n]) for n in sizes])
            ys = np.concatenate([per[n] for n in sizes])
            bs = []
            diffs = {n: [] for n in sizes[1:]}
            for _ in range(B):
                samp = {n: per[n][rng.integers(0, len(per[n]), len(per[n]))] for n in sizes}
                bs.append(slope(xs, np.concatenate([samp[n] for n in sizes])))
                for n in sizes[1:]:
                    diffs[n].append(samp[n].mean() - samp[sizes[0]].mean())
            res["slope_per_doubling"] = dict(est=float(slope(xs, ys)), ci=ci(bs),
                                             relative_to_q24=float(slope(xs, ys) / per[sizes[0]].mean()))
            res["q_minus_q24"] = {n: dict(est=float(per[n].mean() - per[sizes[0]].mean()), ci=ci(diffs[n]))
                                  for n in sizes[1:]}
            # 2. pooled q (every pod of every run weighted equally) -> prediction at each size
            pooled = lambda d: np.concatenate([d[n] for n in sizes]).mean()  # noqa: E731
            allpods = {n: np.concatenate([r["q"] for r in runs[n]]) * 100 for n in sizes}
            qp = float(np.concatenate(list(allpods.values())).mean())
            pred = {}
            for n in sizes:
                gaps = []
                for _ in range(2000):
                    # resample whole runs at every size (runs are the independent units)
                    qb = np.concatenate([np.concatenate([runs[m][i]["q"] for i in rng.integers(0, len(runs[m]), len(runs[m]))])
                                         for m in sizes]).mean() * 100
                    mb = meas[n][rng.integers(0, len(meas[n]), len(meas[n]))].mean()
                    gaps.append(mb - 100 * (1 - (1 - qb / 100) ** n))
                p = 100 * (1 - (1 - qp / 100) ** n)
                pred[n] = dict(predicted=float(p), measured=float(meas[n].mean()), gap=float(meas[n].mean() - p), gap_ci=ci(gaps))
            res["pooled_q"] = qp
            res["pooled_prediction"] = pred
            # leave-one-size-out: predict each size from the pods of all the OTHER sizes only
            loso = {}
            for n in sizes:
                others = [m for m in sizes if m != n]
                q_o = np.concatenate([allpods[m] for m in others]).mean()
                gaps = []
                for _ in range(2000):
                    qb = np.concatenate([np.concatenate([runs[m][i]["q"] for i in rng.integers(0, len(runs[m]), len(runs[m]))])
                                         for m in others]).mean() * 100
                    mb = meas[n][rng.integers(0, len(meas[n]), len(meas[n]))].mean()
                    gaps.append(mb - 100 * (1 - (1 - qb / 100) ** n))
                p = 100 * (1 - (1 - q_o / 100) ** n)
                loso[n] = dict(q_others=float(q_o), predicted=float(p), measured=float(meas[n].mean()),
                               gap=float(meas[n].mean() - p), gap_ci=ci(gaps))
            res["leave_one_size_out"] = loso
            # weighted slope: a run's mean q has variance ~ 1/N, so weight each run by N
            wls = lambda x, y: np.polyfit(np.log2(x), y, 1, w=np.sqrt(x))[0]  # noqa: E731
            bs_w = []
            for _ in range(B):
                samp = {n: per[n][rng.integers(0, len(per[n]), len(per[n]))] for n in sizes}
                bs_w.append(wls(xs, np.concatenate([samp[n] for n in sizes])))
            # margin: change in q that moves the 261-pod share by 3 points = 3 / (N (1-q)^(N-1))
            margin = 3 / (261 * (1 - qp / 100) ** 260)
            res["weighted_slope_per_doubling"] = dict(est=float(wls(xs, ys)), ci=ci(bs_w), ci90=[float(np.percentile(bs_w, 5)), float(np.percentile(bs_w, 95))],
                                                      change_24_to_261=float(wls(xs, ys) * np.log2(261 / 24)),
                                                      margin_q_for_3pt_at_261=float(margin))
        out[str(mttf)] = res
    json.dump(out, open(os.path.join(RQ1, "rq1_per_pod_stats.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
