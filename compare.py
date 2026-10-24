#!/usr/bin/env python3
"""Compare a CorrOpt run with an LG+CorrOpt run on the same trace.

usage: compare.py <corropt.dat> <lg_corropt.dat> <label> [outdir]
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

YEAR_START, YEAR_END = 345600, 31881600  # same one-year window as the authors' scripts


def load(path):
    df = pd.read_csv(path, sep="\t")
    # drop repeated rows
    keep = df.drop(columns="time").ne(df.drop(columns="time").shift()).any(axis=1)
    return df[keep].reset_index(drop=True)


def main():
    co_path, lg_path, label = sys.argv[1:4]
    outdir = sys.argv[4] if len(sys.argv) > 4 else os.path.dirname(co_path)
    co, lg = load(co_path), load(lg_path)
    assert len(co) == len(lg) and (co.time.values == lg.time.values).all(), "runs not aligned"

    df = pd.DataFrame({
        "time": co.time,
        "pen_co": co.total_effective_penalty,
        "pen_lg": lg.total_effective_penalty,
        "minpaths_co": co.min_per_tor_paths,
        "minpaths_lg": lg.min_per_tor_paths,
        "mincap_co": co.min_per_pod_capacity,
        "mincap_lg": lg.min_per_pod_capacity,
        "corrupting_co": co.curr_corrupting_links,
        "lgports_lg": lg.max_lg_ports_per_pipe,
    })
    df = df.query("@YEAR_START <= time <= @YEAR_END").copy()
    df["gain"] = df.pen_co / df.pen_lg
    df["dcap"] = df.mincap_co - df.mincap_lg

    g = df.gain
    stats = {
        "label": label,
        "rows": len(df),
        "frac_gain_le_1.01": float((g <= 1.01).mean()),
        "gain_p50": float(g.median()),
        "gain_p90": float(g.quantile(0.9)),
        "gain_max": float(g.max()),
        "log10_ratio_of_mean_penalty": float(np.log10(df.pen_co.mean() / df.pen_lg.mean())),
        "frac_time_corrupting_link_active_co": float((df.corrupting_co > 0).mean()),
        "max_concurrent_active_corrupting_co": int(df.corrupting_co.max()),
        "dcap_max": float(df.dcap.max()),
        "dcap_frac_nonzero": float((df.dcap != 0).mean()),
        "min_paths_per_tor_co": int(df.minpaths_co.min()),
        "min_paths_per_tor_lg": int(df.minpaths_lg.min()),
        "max_lg_ports_per_pipe": int(df.lgports_lg.max()),
    }
    for k, v in stats.items():
        print(f"{k:40s} {v}")
    pd.DataFrame([stats]).to_csv(os.path.join(outdir, f"summary_{label}.csv"), index=False)

    days = (df.time - YEAR_START) / 86400
    fig, ax = plt.subplots(1, 3, figsize=(15, 3.6))
    ax[0].step(days, df.pen_co, where="post", label="CorrOpt", lw=0.8)
    ax[0].step(days, df.pen_lg, where="post", label="LG + CorrOpt", lw=0.8)
    ax[0].set_yscale("log"); ax[0].set_xlabel("day"); ax[0].set_ylabel("total effective penalty")
    ax[0].legend(); ax[0].set_title("Penalty over the year")
    gs = np.sort(g.values)
    ax[1].plot(gs, np.arange(1, len(gs) + 1) / len(gs))
    ax[1].set_xscale("log"); ax[1].set_xlabel("gain (CorrOpt / LG+CorrOpt)"); ax[1].set_ylabel("CDF")
    ax[1].set_title("Gain CDF (cf. Fig. 16a)")
    ds = np.sort(df.dcap.values)
    ax[2].plot(ds, np.arange(1, len(ds) + 1) / len(ds))
    ax[2].set_xlabel("decrease in least capacity per pod (Gbps)"); ax[2].set_ylabel("CDF")
    ax[2].set_title("Capacity cost CDF (cf. Fig. 16b)")
    fig.suptitle(label); fig.tight_layout()
    out = os.path.join(outdir, f"compare_{label}.png")
    fig.savefig(out, dpi=110)
    print("plot:", out)


if __name__ == "__main__":
    main()
