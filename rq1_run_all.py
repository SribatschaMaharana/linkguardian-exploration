#!/usr/bin/env python3
"""RQ1 runs: generate traces, run CorrOpt at c = 50%, parse, compress logs.

Resumable: a run whose result JSON exists is skipped. Every trace is kept.
Records the simulator's own exit status, and checks
that each run reaches the end of the one-year window.

Usage: rq1_run_all.py [--jobs 4] [--only SETUP_PREFIX ...]
Results: runs/rq1/results/<run>.json, run log in runs/rq1/run_log.txt
"""
import argparse
import gzip
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rq1_per_pod_blocked  # noqa: E402

SIM = os.path.join(ROOT, "linkguardian", "simulator")
PY = os.path.join(ROOT, ".venv-lg", "bin", "python")
RQ1 = os.path.join(ROOT, "runs", "rq1")
Y1 = 31881600
MIN_FREE_GB = 3

# (pods, mttf_hrs, seed ids). Existing runs are listed in EXISTING and only parsed, not rerun.
SETUPS = [
    (24, 10000, range(4, 11)),
    (48, 10000, range(2, 11)),
    (96, 10000, range(2, 11)),
    (144, 10000, range(1, 11)),
    (24, 5000, range(1, 11)),
    (261, 10000, range(1, 3)),
]
EXISTING = {  # run name -> existing CorrOpt c=50 output dir
    **{f"p24_mttf10k_s{i}": f"runs/sweep/out/p24_mttf10k_s{i}-corropt_50" for i in (1, 2, 3)},
    "p48_mttf10k_s1": "runs/sweep/out/p48_mttf10k_s1-corropt_50",
    "p96_mttf10k_s1": "runs/rq1_timing/out/p96_mttf10k_s1-corropt_50",
}
PAPER_TRACE = os.path.join(SIM, "eval_traces", "sigcomm23-eval", "fbfabric_100k_os1_mttf10k-trace.json")


def topo(pods):
    return {"num_pods": pods, "oversubscription": 1, "link_capacity": 100, "tors_per_pod": 48}


def name_of(pods, mttf, seed):
    return f"p{pods}_mttf{mttf // 1000}k_s{seed}"


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(os.path.join(RQ1, "run_log.txt"), "a") as f:
        f.write(line + "\n")


def free_gb():
    return shutil.disk_usage(ROOT).free / 2**30


def make_trace(pods, mttf, name):
    path = os.path.join(RQ1, "traces", f"{name}-trace.json")
    if os.path.exists(path):
        return path
    inp = os.path.join(RQ1, "inputs", f"{name}.json")
    json.dump({"name": name, "topo_type": 3, "topo_params": topo(pods), "mttf_hrs": mttf, "max_duration_hrs": 9000,
               "loss_rate_dist_file": "./dist_data/loss_rates_dist-corropt.json",
               "output_dir": os.path.join(RQ1, "traces")}, open(inp, "w"), indent=2)
    r = subprocess.run([PY, "generate_loss_trace.py", inp], cwd=os.path.join(SIM, "trace_generator"),
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(path):
        raise RuntimeError(f"trace generation failed for {name}: {r.stderr[-500:]}")
    return path


def save_result(name, pods, mttf, out_dir, extra):
    r = rq1_per_pod_blocked.analyze(out_dir)
    r.update(name=name, pods=pods, mttf=mttf, out_dir=os.path.relpath(out_dir, ROOT), **extra)
    r["independent_prediction"] = float(r["independent_prediction"])
    json.dump(r, open(os.path.join(RQ1, "results", f"{name}.json"), "w"))
    return r


def run_one(pods, mttf, name, trace):
    tag = f"{name}-corropt_50"
    out = os.path.join(RQ1, "out", tag)
    os.makedirs(out, exist_ok=True)
    cfg = os.path.join(RQ1, "configs", f"{tag}.json")
    json.dump({"topology": {"topo_type": 3, "topo_params": topo(pods)}, "failure_event_trace": trace,
               "solution": 3, "solution_params": {"capacity_constraint_percent": 50}, "output_dir": out},
              open(cfg, "w"), indent=2)
    while free_gb() < MIN_FREE_GB:
        log(f"{name}: waiting, only {free_gb():.1f} GB free")
        time.sleep(120)
    t0 = time.time()
    with open(os.path.join(out, "stdout.txt"), "w") as so:
        status = subprocess.run([PY, "main.py", cfg], cwd=SIM, stdout=so, stderr=subprocess.STDOUT).returncode
    secs = int(time.time() - t0)
    if status != 0:
        log(f"{name}: FAILED simulator exit={status} secs={secs}")
        return None
    r = save_result(name, pods, mttf, out, {"secs": secs, "exit": status})
    if r["last_time"] < Y1:
        log(f"{name}: WARNING run ended at {r['last_time']} before end of year")
    for f in os.listdir(out):  # compress the large log once parsed
        if f.endswith(".log"):
            p = os.path.join(out, f)
            with open(p, "rb") as a, gzip.open(p + ".gz", "wb", compresslevel=6) as b:
                shutil.copyfileobj(a, b)
            os.remove(p)
    log(f"{name}: exit=0 secs={secs} blocked={r['dat_blocked']:.2%} free={free_gb():.1f}GB")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", nargs="*", help="run names or prefixes to include")
    args = ap.parse_args()
    for d in ("inputs", "traces", "configs", "out", "results"):
        os.makedirs(os.path.join(RQ1, d), exist_ok=True)

    def wanted(n):
        return not args.only or any(n.startswith(p) for p in args.only)

    # existing runs: parse only (logs left as they are)
    for name, d in EXISTING.items():
        if wanted(name) and not os.path.exists(os.path.join(RQ1, "results", f"{name}.json")):
            pods, mttf = int(name.split("_")[0][1:]), int(name.split("_")[1][4:-1]) * 1000
            save_result(name, pods, mttf, os.path.join(ROOT, d), {"secs": None, "exit": 0, "reused": True})
            log(f"{name}: parsed existing run")

    jobs = []
    for pods, mttf, seeds in SETUPS:
        for s in seeds:
            jobs.append((pods, mttf, name_of(pods, mttf, s)))
    jobs.append((261, 10000, "p261_mttf10k_paper"))
    jobs = [j for j in jobs if wanted(j[2]) and not os.path.exists(os.path.join(RQ1, "results", f"{j[2]}.json"))]

    # traces first (seconds each), sequentially; the generator is unseeded so keep every file
    traces = {}
    for pods, mttf, name in jobs:
        traces[name] = PAPER_TRACE if name.endswith("paper") else make_trace(pods, mttf, name)
    log(f"{len(jobs)} runs to do, {free_gb():.1f} GB free")

    with ThreadPoolExecutor(args.jobs) as ex:
        futs = {ex.submit(run_one, p, m, n, traces[n]): n for p, m, n in jobs}
        for f in as_completed(futs):
            try:
                f.result()
            except Exception as e:  # keep the batch going; the failure is in the log
                log(f"{futs[f]}: ERROR {e!r}")
    log("batch done")


if __name__ == "__main__":
    main()
