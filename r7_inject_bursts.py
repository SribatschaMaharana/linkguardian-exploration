#!/usr/bin/env python3
"""Report 7: turn an independent failure trace into a correlated (burst) trace.

A share f of one link type's failure events inside the measured year is removed and put back as
bursts of k links that start corrupting together (1 s apart). Each burst takes the time of one of the
removed events and one shared loss rate drawn from the removed events (CorrOpt [2] reports that
links hit by one shared component start "roughly the same time" with "similar corruption loss
rates"). The number of failures of that link type stays the same; the regrouped ones move in time.

Link IDs for the FbFabric topology with P pods (topology/topology.py:1173-1231 in [3]):
  uplink  ToR t (0-47) of pod p to fabric switch f (0-3):  p*192 + t*4 + f
  spine   fabric f of pod p to core switch c (0-47) of plane f:  192P + f*48P + c*P + p

Modes
  tor_uplinks     k of the 4 uplinks of one ToR                 (failure of one ToR switch's ports)
  fabric_uplinks  k uplinks of one fabric switch, k different ToRs (breakout cable on a fabric switch)
  fabric_spine    k spine links of one fabric switch           (breakout cable / backplane, spine side)
  core_xpod       one core switch's links into k different pods (shared spine switch / fibre trunk)
  placebo_uplinks same removal of uplink events, each put back alone at its own time on a random uplink

Usage: r7_inject_bursts.py <in_trace> <out_trace> <mode> <f> <k> <seed>
"""
import json
import random
import sys

Y0, Y1 = 345600, 31881600  # measured one-year window (rq1_per_pod_blocked.py)
UPLINK_MODES = {"tor_uplinks", "fabric_uplinks", "placebo_uplinks"}


def members(mode, k, P, rng):
    U = 192 * P
    if mode == "tor_uplinks":
        p, t = rng.randrange(P), rng.randrange(48)
        return [p * 192 + t * 4 + f for f in rng.sample(range(4), k)]
    if mode == "fabric_uplinks":
        p, f = rng.randrange(P), rng.randrange(4)
        return [p * 192 + t * 4 + f for t in rng.sample(range(48), k)]
    if mode == "fabric_spine":
        p, f = rng.randrange(P), rng.randrange(4)
        return [U + f * 48 * P + c * P + p for c in rng.sample(range(48), k)]
    if mode == "core_xpod":
        f, c = rng.randrange(4), rng.randrange(48)
        return [U + f * 48 * P + c * P + p for p in rng.sample(range(P), k)]
    raise ValueError(mode)


def inject(d, mode, f, k, seed):
    rng = random.Random(seed)
    P = d["topo_params"]["num_pods"]
    U = 192 * P
    ev = [list(e) for e in d["failure_events_list"]]
    is_up = mode in UPLINK_MODES
    cand = [i for i, e in enumerate(ev) if Y0 <= e[0] <= Y1 and ((e[1] < U) == is_up)]
    n_bursts = round(f * len(cand) / k)
    removed = rng.sample(cand, n_bursts * k)
    rem_ev = [ev[i] for i in removed]
    drop = set(removed)
    kept = [e for i, e in enumerate(ev) if i not in drop]
    new = []
    if mode == "placebo_uplinks":
        for t, _, lr in rem_ev:
            new.append([t, rng.randrange(U), lr])
    else:
        for b in range(n_bursts):
            grp = rem_ev[b * k:(b + 1) * k]
            t = grp[0][0]
            lr = rng.choice(grp)[2]
            new += [[t + j, l, lr] for j, l in enumerate(members(mode, k, P, rng))]
    ev = sorted(kept + new, key=lambda e: e[0])
    for i in range(1, len(ev)):  # unique times, decided here so the simulator never shifts them
        if ev[i][0] <= ev[i - 1][0]:
            ev[i][0] = ev[i - 1][0] + 1
    d = dict(d)
    d["failure_events_list"] = ev
    d["total_failure_events"] = len(ev)
    d["first_event_time"], d["last_event_time"] = ev[0][0], ev[-1][0]
    d["burst"] = dict(mode=mode, f=f, k=k, seed=seed, class_events_in_year=len(cand),
                      moved=len(removed), bursts=n_bursts if mode != "placebo_uplinks" else 0)
    return d


def main():
    inp, outp, mode, f, k, seed = sys.argv[1:7]
    d = inject(json.load(open(inp)), mode, float(f), int(k), int(seed))
    d["name"] = d["name"] + f"-{mode}_k{k}_f{f}"
    json.dump(d, open(outp, "w"))
    print(outp, d["burst"])


if __name__ == "__main__":
    main()
