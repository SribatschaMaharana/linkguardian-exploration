#!/usr/bin/env python3
"""Configs for the paper's full-size (261 pod) c=75 runs, with output in runs/paper75."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "linkguardian", "simulator", "simulation_configs", "sigcomm23_eval")
OUT = os.path.join(ROOT, "runs", "paper75")

paths = []
for tag in ("corropt_75", "lg_corropt_75"):
    cfg = json.load(open(os.path.join(SRC, f"fbfabric_100k_os1-{tag}.json")))
    cfg["output_dir"] = os.path.join(OUT, f"fbfabric_100k_os1-{tag}")
    os.makedirs(cfg["output_dir"], exist_ok=True)
    os.makedirs(os.path.join(OUT, "configs"), exist_ok=True)
    path = os.path.join(OUT, "configs", f"fbfabric_100k_os1-{tag}.json")
    json.dump(cfg, open(path, "w"), indent=2)
    paths.append(path)
print("\n".join(paths))
