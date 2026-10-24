#!/usr/bin/env python3
"""Configs for the other built-in policies on the baseline trace (they ignore c, so one run each)."""
import json
import os
import sys

from make_sweep import LG_PERF, RUNS, topo

TRACE = "p24_mttf10k_s1"
POLICIES = {1: "donothing", 2: "disablerepair", 4: "lgonly"}


def main():
    trace = os.path.join(RUNS, "traces", f"{TRACE}-trace.json")
    cfgs = []
    for sol, name in POLICIES.items():
        tag = f"{TRACE}-{name}"
        params = {"lg_performance_json": LG_PERF} if sol == 4 else {}
        outdir = os.path.join(RUNS, "out", tag)
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(RUNS, "configs", f"{tag}.json")
        json.dump({"topology": {"topo_type": 3, "topo_params": topo(24)}, "failure_event_trace": trace,
                   "solution": sol, "solution_params": params, "output_dir": outdir}, open(path, "w"), indent=2)
        cfgs.append(path)
    print("\n".join(cfgs))


if __name__ == "__main__":
    sys.exit(main())
