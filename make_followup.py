#!/usr/bin/env python3
"""Extra runs on the baseline trace: partial deployment at c=75, and c from 55 to 70."""
import os
import sys

from make_sweep import RUNS, config

TRACE = "p24_mttf10k_s1"
PODS = 24
DEPLOYS = [25, 50, 75]  # % of pods with LG
CAPS = [55, 60, 65, 70]


def main():
    trace = os.path.join(RUNS, "traces", f"{TRACE}-trace.json")
    cfgs = [config(TRACE, PODS, trace, 75, 5, d) for d in DEPLOYS]
    cfgs += [config(TRACE, PODS, trace, c, s) for c in CAPS for s in (3, 5)]
    print("\n".join(cfgs))


if __name__ == "__main__":
    sys.exit(main())
