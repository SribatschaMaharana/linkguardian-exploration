#!/usr/bin/env python3
"""Rebuild per-pod blocked time from a CorrOpt .log and compare it with the .dat file.

Blocked share of the year = time with at least one corrupting link left on. If pods are independent,
1 - product(1 - pod share) should match the network-wide blocked share measured in the same run.
Also classifies what each ToR had already lost when a link was first left on.

Usage: rq1_per_pod_blocked.py <corropt_run_dir> [<corropt_run_dir> ...]
"""
import glob
import gzip
import os
import re
import sys

import numpy as np
import pandas as pd

Y0, Y1 = 345600, 31881600  # same one-year window as compare.py
SWITCHES_PER_POD = 52      # 48 ToRs + 4 fabric switches; ToR IDs are assigned pod by pod

TIME = re.compile(r"(?:failure at|Recovered: Link \d+ \[\w+\] at) (\d+)")
CANNOT = re.compile(r"ToR (\d+) breaks capacity constraint\. CANNOT DISABLE link (\d+)")
CURRENT = re.compile(r"\[CorrOpt\] (?:Current c|C)orrupting links: (.*)")
RELEASED = re.compile(r"solution cb scheduled recovery: link (\d+)")  # a link now disabled for repair
PATHS = re.compile(r"ToR (\d+): curr paths to core = (\d+)/192")


def analyze(run_dir):
    log = (glob.glob(os.path.join(run_dir, "*.log")) or glob.glob(os.path.join(run_dir, "*.log.gz")))[0]
    dat = glob.glob(os.path.join(run_dir, "*.dat"))[0]
    link_pod, active, now = {}, set(), Y0
    time_in_state = {}
    first_paths = []
    pending = None

    def advance(to):
        nonlocal now
        to = min(max(to, Y0), Y1)
        if to > now:
            key = frozenset(link_pod[l] for l in active)
            time_in_state[key] = time_in_state.get(key, 0) + to - now
            now = to

    opener = gzip.open if log.endswith(".gz") else open
    with opener(log, "rt", errors="ignore") as f:
        for line in f:
            m = TIME.search(line)
            if m:
                advance(int(m[1]))
                continue
            m = CANNOT.search(line)
            if m:
                tor, link = int(m[1]), int(m[2])
                link_pod[link] = tor // SWITCHES_PER_POD
                active.add(link)
                pending = tor
                continue
            m = PATHS.search(line)
            if m and pending == int(m[1]):
                first_paths.append(int(m[2]))
                pending = None
                continue
            m = CURRENT.search(line)
            if m:
                active = {int(x) for x in re.findall(r"\d+", m[1])}
                continue
            m = RELEASED.search(line)
            if m:
                active.discard(int(m[1]))
    advance(Y1)

    total = sum(time_in_state.values())
    blocked = sum(v for k, v in time_in_state.items() if k) / total
    pods = {p for k in time_in_state for p in k}
    share = {p: sum(v for k, v in time_in_state.items() if p in k) / total for p in pods}
    predicted = 1 - np.prod([1 - s for s in share.values()])

    d = pd.read_csv(dat, sep="\t")
    t = np.clip(d.time.values, Y0, Y1)
    dt = np.diff(t, append=Y1)
    dat_blocked = float(((d.curr_corrupting_links.values > 0) * dt).sum() / dt.sum())
    # per-event (row) average used in Reports 3-4: drop duplicate step rows, keep the year window
    keep = d.drop(columns="time").ne(d.drop(columns="time").shift()).any(axis=1)
    y = d[keep].query("@Y0 <= time <= @Y1")
    return dict(run=os.path.basename(run_dir), dat_blocked=dat_blocked, log_blocked=blocked,
                row_blocked=float((y.curr_corrupting_links > 0).mean()),
                max_stuck=int(y.curr_corrupting_links.max()), min_tor_paths=int(y.min_per_tor_paths.min()),
                last_time=int(d.time.max()), independent_prediction=predicted, pods_ever_blocked=len(pods),
                pod_share={int(k): v for k, v in share.items()}, first_paths=first_paths)


def main():
    for run_dir in sys.argv[1:]:
        r = analyze(run_dir)
        p = np.array(r["first_paths"])
        print(f"{r['run']}: .dat {r['dat_blocked']:.1%}, rebuilt from log {r['log_blocked']:.1%}, "
              f"independent prediction {r['independent_prediction']:.1%}, pods ever blocked {r['pods_ever_blocked']}, "
              f"left-on events {len(p)}: ToR had 97-144 paths {int(((p > 96) & (p <= 144)).sum())}, "
              f"96 or fewer {int((p <= 96).sum())}, over 144 {int((p > 144).sum())}")


if __name__ == "__main__":
    sys.exit(main())
