# FrostFlow: dynamic CRITIC-based putaway assignment for food cold warehouses

Simulation code, seed-level results and verification reports accompanying the manuscript
*Adaptive CRITIC-based storage location assignment in food cold warehouses: operational trade-offs under compatibility and capacity constraints*.

FrostFlow filters infeasible locations with five mandatory placement constraints (H1–H5), ranks the
remaining candidates with five criteria (S1 picking priority, S2 grouping, S3 load balancing,
S4 rack level, S5 proximity) weighted per decision by CRITIC, and conditionally excludes aisles that
would become critically full. It is compared with six benchmark policies (Random, Nearest, ABC-class,
SAW-Equal, Entropy, Retrospective CRITIC-fixed) on semi-synthetic data.

> **Scope.** The data are semi-synthetic: real retail demand (Corporación Favorita) combined with
> public storage parameters (USDA FoodKeeper) and documented warehouse assumptions. There is no
> validation against a real warehouse. Verification here means software and numerical consistency,
> not physical or regulatory compliance.

**Archive:** https://doi.org/10.5281/zenodo.24862521 (always resolves to the latest version).

## Repository layout

| Folder | Content |
|---|---|
| `02_Source_Code/` | Python simulator and the 15-step pipeline (`run_all.py`), verification script, figure and export scripts, `make_frontier_figure.py`, the base warehouse layout (`warehouse_layout.json`, generated from seed 42 and fixed for all 30 seeds) and the table of parameter sources (`parameter_sources_EN.xlsx`) |
| `04_Analysis_Results/` | Seed-level and summary results: 7 policies x 30 seeds (`replications_*`), 4x2 factorial (`factorial_*`), multi-seed ablation (`ablation_*`), independently pre-calibrated fixed weights (`precal_*`, `fixed_weights.json`), sensitivity analyses, base-case CRITIC weight summary and daily occupancy |
| `05_Verification_Validation/` | Event-replay verification report (seed 42), consistency checks, manifest with file hashes |
| `06_Exported_Tables_Figures/` | Figures (`fig1`–`fig7`) and tables used in the manuscript |

## Experimental design (short)

* Evaluation seeds 1–30 (identical pallet streams for all policies within a seed); calibration seeds 101–110 (disjoint from the evaluation seeds); seed 42 for the base case and local sensitivity analysis.
* The 152-SKU set and the base warehouse layout are fixed; the seed changes shelf lives, masses, order-cycle offsets, blocked locations, meat/poultry zone assignment and random choices.
* The CRITIC weight vector is logged for a random 2% of post-warm-up decisions. The retrospective fixed weights are the mean of this log; an independent set of fixed weights is calibrated on seeds 101–110.
* Statistics: exact two-sided Wilcoxon signed-rank test, Holm correction within each family and metric, rank-biserial effect size, t-based 95% confidence intervals.

## Data that are NOT included

The Favorita data and every file derived from them are not redistributed (competition rules):
`train.csv`, `items.csv`, `stores.csv`, `cold_demand_daily.csv`, `sku_*.csv`, `pallet_flows.csv`, `assignments.csv`.
Download the raw files from Kaggle (login and acceptance of the competition rules required):
<https://www.kaggle.com/competitions/favorita-grocery-sales-forecasting/data>.
`FoodKeeper Data.json` is public (CC0): <https://catalog.data.gov/dataset/fsis-foodkeeper-data>.

## How to reproduce

Requirements: Python >= 3.10 and `pip install -r 02_Source_Code/requirements.txt`.

1. Create an empty working folder and copy **all files of `02_Source_Code/`** into it (the scripts read and write files in the same folder).
2. Add `train.csv`, `items.csv`, `stores.csv` (Kaggle) and `FoodKeeper Data.json`.
3. Run `python run_all.py` (all 15 steps). Useful options: `--from N` (restart from step N), `--skip-filter` (skip the slow step 1 if `cold_demand_daily.csv` already exists), `--check` (only compare existing results).
4. After the pipeline has produced its outputs, run the simulator verification: `python verify_frostflow.py --real --seed 42`.
5. Figure 6 of the manuscript (two-objective frontier) is drawn from `replications_summary.csv` by `python make_frontier_figure.py`. Figure titles can be switched off with `TITLE_POS = "none"` at the top of `make_figures.py`.

Environment variables: `FF_REPS` (number of seeds, default 30), `FF_WORKERS` (parallel processes).
The 30-seed replications and the extra experiments run in parallel and can take from tens of
minutes to a few hours depending on the number of CPU cores.

**Without the Favorita data** you can still:

* inspect all seed-level results in `04_Analysis_Results/`;
* recompute every statistical test and summary from `replications_raw.csv`, `factorial_raw.csv`,
  `ablation_raw.csv` and `extra_raw.csv`: copy these CSVs next to the scripts from `02_Source_Code/`
  and run `python extra_analysis.py`;
* read the verification report in `05_Verification_Validation/`.

End-to-end regeneration of the 30 demand-driven pallet streams, and re-running the verification,
require the Favorita data.

## Pipeline steps

1 field filter · 2 SKU profile · 3 SKU attributes · 4 SKU physical parameters · 5 compatibility ·
6 pallet flows · 7 warehouse layout · 8 seven-policy simulation · 9 local sensitivity (16 scenarios) ·
10 30-seed replications · 11 meat/poultry-share sensitivity · 12 independent CRITIC-fixed calibration ·
13 factorial, ablation and pre-calibration experiments · 14 figures · 15 English exports.

## Key results (30 seeds)

See `04_Analysis_Results/replications_summary.csv`, `factorial_summary.csv`, `ablation_summary.csv`
and `precal_summary.csv`. All reported p-values are in the matching `*_tests.csv` files.

## Licence and citation

MIT (see `LICENSE`) for the code, results and reports.
If you use this material, please cite the manuscript and the Zenodo archive
(DOI: 10.5281/zenodo.24862521).
