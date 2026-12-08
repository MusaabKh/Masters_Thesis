# legacy_runs

The November 2026 run records that the thesis cites, copied unchanged from the original run store
(`Thesis_Experimentation/runs`). Every number in the thesis that comes from a simulation run can be traced
to a study or run record in this folder. The current code writes new runs to `runs/`; this folder is only read.

Layout (the same as `runs/`, so the app and the analysis scripts can read it):

- `<simulator>/studies/<study id>/`: study.json, results.csv, runs.csv and summary.csv (repeated studies), saved charts.
- `<simulator>/provenance/<run id>.json`: one record per run, plus `index.jsonl` for the runs in this folder.
- `<simulator>/scenarios/`: the saved scenarios the cited comparisons and the reproducibility check use.
- `results/`: the November outputs of the experiments the thesis reports (E2, E3, E5, E6).
- `INDEX.csv`: which thesis table, figure or experiment uses which study or run.

Simulators: `madaster`, `traffic_sim` (traffic-simulation.de), `netlogo` (NetLogo Web), `enroads` (En-ROADS).

Renamed labels: studies labelled `P1-on`/`P1-off` (experiment E2) and `P2_…` (experiment E5) in the
original store carry `E2-on`/`E2-off` and `E5_…` here; INDEX.csv keeps the original study id. One E2 study,
`20261127-004924_sweep1d_E2-on_S1-E`, ran with the checks off despite its label (every record carries the
"checks off" note). Nothing else was changed.

Included as well: the source records of runs that were served from the cache (`source_run_id`) and the
records saved with the cited scenarios. Experiments E4 (product data) and E8 (language-model explanations)
use no further run records; E6's interrupted run left no run record, only the change-log entry described
in `results/E6_crash_recovery/LOG.md`.
