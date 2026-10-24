#!/usr/bin/env python3
"""Generate failure traces and simulator configs for the main sweep. Prints the config paths."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM = os.path.join(ROOT, "linkguardian", "simulator")
PY = os.path.join(ROOT, ".venv-lg", "bin", "python")
RUNS = os.path.join(ROOT, "runs", "sweep")
LG_PERF = "./solutions/lg_perf_files/lg_100g_perf.json"  # relative to SIM

# name, pods, mttf (hours)
TRACES = [
    ("p24_mttf10k_s1", 24, 10000),
    ("p24_mttf10k_s2", 24, 10000),
    ("p24_mttf10k_s3", 24, 10000),
    ("p24_mttf2500_s1", 24, 2500),   # 4x more frequent failures
    ("p48_mttf10k_s1", 48, 10000),   # 2x larger network
]
CAPS = [50, 75]
SOLUTIONS = {3: "corropt", 5: "lgcorropt"}
PARTIAL = [("p24_mttf2500_s1", 75, 50)]  # trace, c, % of pods with LG


def topo(pods):
    return {"num_pods": pods, "oversubscription": 1, "link_capacity": 100, "tors_per_pod": 48}


def gen_trace(name, pods, mttf):
    out = os.path.join(RUNS, "traces", f"{name}-trace.json")
    if os.path.exists(out):
        return out
    inp = os.path.join(RUNS, "inputs", f"{name}.json")
    json.dump({"name": name, "topo_type": 3, "topo_params": topo(pods), "mttf_hrs": mttf,
               "max_duration_hrs": 9000, "loss_rate_dist_file": "./dist_data/loss_rates_dist-corropt.json",
               "output_dir": os.path.join(RUNS, "traces")}, open(inp, "w"), indent=2)
    subprocess.run([PY, "generate_loss_trace.py", inp], cwd=os.path.join(SIM, "trace_generator"),
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


def config(trace_name, pods, trace_path, c, sol, deploy=100):
    tag = f"{trace_name}-{SOLUTIONS[sol]}" + (f"-dep{deploy}" if deploy != 100 else "") + f"_{c}"
    params = {"capacity_constraint_percent": c}
    if sol == 5:
        params.update({"lg_performance_json": LG_PERF, "deployment_percent": deploy})
    outdir = os.path.join(RUNS, "out", tag)
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(RUNS, "configs", f"{tag}.json")
    json.dump({"topology": {"topo_type": 3, "topo_params": topo(pods)}, "failure_event_trace": trace_path,
               "solution": sol, "solution_params": params, "output_dir": outdir}, open(path, "w"), indent=2)
    return path


def main():
    for d in ("inputs", "traces", "configs", "out"):
        os.makedirs(os.path.join(RUNS, d), exist_ok=True)
    pods_of = {n: p for n, p, _ in TRACES}
    paths = {n: gen_trace(n, p, m) for n, p, m in TRACES}
    cfgs = [config(n, pods_of[n], paths[n], c, s) for n in paths for c in CAPS for s in SOLUTIONS]
    cfgs += [config(n, pods_of[n], paths[n], c, 5, dep) for n, c, dep in PARTIAL]
    print("\n".join(cfgs))


if __name__ == "__main__":
    sys.exit(main())
