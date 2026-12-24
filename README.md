# linkguardian-exploration

Scripts for running the LinkGuardian simulator (https://github.com/NUS-SNL/linkguardian) with different settings.

Put this folder next to a clone of `linkguardian/` and a Python env in `.venv-lg/`.

## Run order

1. Make configs (each prints a list of config files):
   ```
   python make_sweep.py > ../runs/sweep_configs.txt          # main runs
   python make_followup.py > ../runs/followup_configs.txt    # c = 55-70, partial deployment
   python make_policies.py > ../runs/policy_configs.txt      # other policies
   python make_fullsize_configs.py > ../runs/paper75_configs.txt   # full-size c = 75
   ```
2. Run them:
   ```
   bash run_sweep.sh ../runs/sweep_configs.txt 4
   ```
3. Summarize: `python summarize_sweep.py` (writes `runs/sweep/summary.csv`)
4. Figures: `python make_figures.py` (writes `figures/`)

`compare.py` compares one CorrOpt run with one LG+CorrOpt run; `summarize_sweep.py` calls it for every pair.

## RQ1: how often CorrOpt is blocked (Reports 5-6)

Blocked share of the year at c = 50% across 24-261 pods and MTTF 10,000 / 5,000 hours, 10 traces per setup
(3 at 261 pods, including the authors' trace).

1. `python rq1_run_all.py --jobs 4` generates traces, runs CorrOpt, parses each log
   (`rq1_per_pod_blocked.py`) and gzips it. Resumable; writes `runs/rq1/results/*.json` and `runs/rq1/run_log.txt`.
2. `python rq1_analyze.py` writes `runs/rq1/rq1_summary.csv`, `rq1_setups.csv` and `rq1_stats.json`
   (independence test, crowding test, bootstrap CIs, regressions).
3. `python make_rq1_figures.py` writes `runs/rq1/figs/`.

`rq1_per_pod_blocked.py <run_dir>` can also be run on its own to compare the network-wide blocked share
with what the run's per-pod blocked shares predict.

## Shared faults (Reports 7-8)

Same 24-pod traces as above, with some failures regrouped into bursts that hit several links at once.
Needs the RQ1 traces and results from the previous section.

1. `python rq1_per_pod_reanalysis.py` writes `runs/rq1/rq1_per_pod_stats.json` (blocked share of a single pod at each size).
2. `python r7_run_bursts.py --jobs 5` makes the burst traces (`r7_inject_bursts.py`) and runs CorrOpt on each. Resumable.
3. `python r7_analyze.py` writes `runs/r7/r7_summary.csv` and `runs/r7/r7_stats.json`.
4. Figures: `make_report7_diagram.py` and `make_report7_figs.py`, then `make_report8_figs.py` and
   `make_report8_burst_fig.py` (write to `Project Report 7/figs/` and `Project Report 8/figs/` next to this folder).
