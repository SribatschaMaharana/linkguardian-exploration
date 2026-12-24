#!/usr/bin/env python3
"""Report 7 burst experiment: for each of the ten 24-pod base traces (MTTF 10,000 h), run CorrOpt at
c = 50% on the base trace and on each burst variant made by r7_inject_bursts.py.

Resumable (a run with a result JSON is skipped). Records the simulator's exit status, checks the run
reaches the end of the year, counts failure events skipped because the link was already disabled,
and gzips the log once parsed.  Results: runs/r7/results/<run>.json, log: runs/r7/run_log.txt
Usage: r7_run_bursts.py [--jobs 5] [--only PREFIX ...]
"""
import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r7_inject_bursts  # noqa: E402
import rq1_per_pod_blocked  # noqa: E402

SIM = os.path.join(ROOT, "linkguardian", "simulator")
PY = os.path.join(ROOT, ".venv-lg", "bin", "python")
R7 = os.path.join(ROOT, "runs", "r7")
Y1 = 31881600
BASES = {f"s{i}": os.path.join(ROOT, "runs", "sweep" if i <= 3 else "rq1", "traces", f"p24_mttf10k_s{i}-trace.json")
         for i in range(1, 11)}
# arm name -> (mode, f, k); base = unmodified trace
ARMS = {
    "base": None,
    "placebo_f26": ("placebo_uplinks", 0.26, 2),
    "tor2_f10": ("tor_uplinks", 0.10, 2),
    "tor2_f26": ("tor_uplinks", 0.26, 2),
    "tor4_f26": ("tor_uplinks", 0.26, 4),
    "fabup4_f26": ("fabric_uplinks", 0.26, 4),
    "fabspine4_f26": ("fabric_spine", 0.26, 4),
    "xpod8_f26": ("core_xpod", 0.26, 8),
    # added after the pilot; kept at the end so earlier arms keep their seeds
    "tor2_f02": ("tor_uplinks", 0.02, 2),
    "tor2_f05": ("tor_uplinks", 0.05, 2),
}
TOPO = {"num_pods": 24, "oversubscription": 1, "link_capacity": 100, "tors_per_pod": 48}
SKIP = re.compile(r"Skipped loss events due to link disabled:\s+(\d+)")


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(os.path.join(R7, "run_log.txt"), "a") as f:
        f.write(line + "\n")


def make_trace(base, arm, seed_idx):
    if ARMS[arm] is None:
        return BASES[base], None
    mode, f, k = ARMS[arm]
    path = os.path.join(R7, "traces", f"{base}-{arm}-trace.json")
    if not os.path.exists(path):
        # seed fixed per (arm, base) so every trace can be rebuilt exactly
        d = r7_inject_bursts.inject(json.load(open(BASES[base])), mode, f, k, seed=1000 * seed_idx + list(ARMS).index(arm))
        d["name"] = f"{base}-{arm}"
        json.dump(d, open(path, "w"))
    return path, json.load(open(path))["burst"]


def run_one(base, arm, trace, burst):
    name = f"{base}-{arm}"
    out = os.path.join(R7, "out", name)
    os.makedirs(out, exist_ok=True)
    cfg = os.path.join(R7, "configs", f"{name}.json")
    json.dump({"topology": {"topo_type": 3, "topo_params": TOPO}, "failure_event_trace": trace,
               "solution": 3, "solution_params": {"capacity_constraint_percent": 50}, "output_dir": out},
              open(cfg, "w"), indent=2)
    t0 = time.time()
    with open(os.path.join(out, "stdout.txt"), "w") as so:
        status = subprocess.run([PY, "main.py", cfg], cwd=SIM, stdout=so, stderr=subprocess.STDOUT).returncode
    secs = int(time.time() - t0)
    if status != 0:
        log(f"{name}: FAILED simulator exit={status} secs={secs}")
        return None
    r = rq1_per_pod_blocked.analyze(out)
    m = SKIP.search(open(os.path.join(out, "stdout.txt")).read())
    r.update(name=name, base=base, arm=arm, burst=burst, secs=secs, exit=status,
             skipped_events=int(m[1]) if m else None, independent_prediction=float(r["independent_prediction"]))
    json.dump(r, open(os.path.join(R7, "results", f"{name}.json"), "w"))
    if r["last_time"] < Y1:
        log(f"{name}: WARNING run ended at {r['last_time']} before end of year")
    for fn in os.listdir(out):
        if fn.endswith(".log"):
            p = os.path.join(out, fn)
            with open(p, "rb") as a, gzip.open(p + ".gz", "wb", compresslevel=6) as b:
                shutil.copyfileobj(a, b)
            os.remove(p)
    log(f"{name}: exit=0 secs={secs} blocked={r['dat_blocked']:.2%} skipped={r['skipped_events']} "
        f"free={shutil.disk_usage(ROOT).free / 2**30:.1f}GB")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    for d in ("traces", "configs", "out", "results"):
        os.makedirs(os.path.join(R7, d), exist_ok=True)
    jobs = []
    for i, base in enumerate(BASES, 1):
        for arm in ARMS:
            name = f"{base}-{arm}"
            if a.only and not any(name.startswith(p) or arm.startswith(p) for p in a.only):
                continue
            if os.path.exists(os.path.join(R7, "results", f"{name}.json")):
                continue
            trace, burst = make_trace(base, arm, i)
            jobs.append((base, arm, trace, burst))
    log(f"{len(jobs)} runs to do")
    with ThreadPoolExecutor(a.jobs) as ex:
        futs = {ex.submit(run_one, *j): f"{j[0]}-{j[1]}" for j in jobs}
        for fu in as_completed(futs):
            try:
                fu.result()
            except Exception as e:
                log(f"{futs[fu]}: ERROR {e!r}")
    log("batch done")


if __name__ == "__main__":
    main()
