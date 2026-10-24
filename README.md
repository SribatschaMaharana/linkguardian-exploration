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
