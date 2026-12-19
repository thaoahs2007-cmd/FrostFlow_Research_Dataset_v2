# FrostFlow: dynamic CRITIC-based putaway assignment for food cold warehouses

Simulation code, seed-level results and verification reports accompanying the manuscript *Adaptive CRITIC-based storage location assignment in food cold warehouses: operational trade-offs under compatibility and capacity constraints*.

**Archive:** https://doi.org/10.5281/zenodo.24862521 (always resolves to the latest archived version).

FrostFlow filters infeasible storage locations using five mandatory placement constraints (H1–H5), evaluates feasible candidates using five criteria, applies a conditional critical-aisle exclusion rule, and ranks retained candidates using decision-specific CRITIC weights. The main experiment compares seven policies: Random, Nearest, Class-based (ABC), SAW-Equal, Entropy, Retrospective CRITIC-fixed and FrostFlow.

The study combines observed retail demand with simulated warehouse attributes, inventory flows and model assumptions. The verification and numerical consistency checks do not establish field validation, physical safety or regulatory compliance.

## Repository contents

| Directory | Contents |
|---|---|
| `02_Source_Code/` | Python preprocessing, simulation, analysis, verification and figure scripts, dependency list, base layout (`warehouse_layout.json`) and parameter sources (`parameter_sources.xlsx`). |
| `04_Analysis_Results/` | Primary, factorial, ablation, pre-calibration and sensitivity results, including seed-level records and statistical comparisons, plus simulated daily pallet counts by temperature zone for the base case (`occupancy_daily.csv`). |
| `05_Verification_Validation/` | Archived real-input verification report, consistency checks and manifest. |
| `06_Exported_Tables_Figures/` | Selected aggregate tables. Earlier figures already in the online repository may use legacy labels or numbering; no new figure files are included in this package. |
| `07_Reproducibility_Audit/` | Archive-only statistical audit, synthetic fixture report, and bootstrap evidence. |

## Experimental design

- Evaluation: seeds 1–30, with shared pallet streams within each seed.
- Base case and local sensitivity: seed 42.
- Pre-calibration: seeds 101–110, separated from evaluation seeds but using the same underlying demand source and base layout.
- Retrospective CRITIC-fixed uses a replication-specific mean of logged dynamic weights. In the primary experiment, successful post-warm-up decisions are logged with probability 0.02. The pre-calibrated vector is computed from all successful post-warm-up decisions in its calibration seeds.
- Statistics: paired Wilcoxon signed-rank comparisons, Holm adjustment within comparison families and indicators, rank-biserial correlations and t-based confidence intervals.

## Data access

The original Favorita demand files and designated intermediate SKU- and pallet-level files are not included in the checked repository snapshots. In particular, `train.csv`, `items.csv`, `stores.csv`, `cold_demand_daily.csv`, `sku_*.csv`, `pallet_flows.csv` and `assignments.csv` must not be uploaded as part of the supplementary release.

Obtain the original data separately from the [Corporación Favorita Grocery Sales Forecasting competition](https://www.kaggle.com/competitions/favorita-grocery-sales-forecasting/data) under its applicable access and usage terms and the [USDA FoodKeeper dataset](https://catalog.data.gov/dataset/fsis-foodkeeper-data). The authors must confirm permission for any further distribution of retained aggregate research outputs. The repository license does not grant rights over third-party input data.

## Reproduction

Use a disposable local working folder so that archived research outputs remain unchanged. Install the dependencies listed in `02_Source_Code/requirements.txt` (Python 3.10 or later is specified in the original instructions).

For the full workflow, copy the files in `02_Source_Code/` into a local working folder, place authorized local copies of `train.csv`, `items.csv`, `stores.csv` and `FoodKeeper Data.json` there, and run `python run_all.py`. Run `python verify_frostflow.py --real --seed 42` after the required inputs and outputs are available. The pipeline has 15 steps, as documented in `run_all.py`; use a fresh workspace for a full rerun.

For archived statistical results, copy `replications_raw.csv` and `extra_raw.csv` from `04_Analysis_Results/` into a disposable folder alongside the analysis scripts. Run `python extra_analysis.py` for supplemental analyses. The `summarise` function in `replications.py` accepts archived primary records; launching `replications.py` as a script initiates simulations instead. The synthetic fixture in `verify_frostflow.py` can also be run without the Favorita source files.

A local audit of the supplementary package reproduced 348 archived statistical comparisons and the 63 displayed numeric entries in manuscript Table 14. The maximum observed absolute difference in t-interval endpoints was 0.0003 KPI units. End-to-end demand-to-results regeneration has not been independently verified. These checks are not new simulation replications.

## Repeat the archive-only audit

From the repository root, after installing the dependencies, run:

```sh
python 07_Reproducibility_Audit/audit_reproducibility.py --out ../frostflow_audit_output
```

The audit stages copies of the existing source files and seed-level results in a temporary directory; it does not launch the complete demand-driven simulation. It checks the update manifest, recomputes statistical tables and bootstrap estimates, and executes the synthetic verification fixture. The archived evidence in the audit folder comes from the prior local supplementary-package audit. It does not certify the full repository or its past versions. Daily aisle-level matrices are not included in the repository. The archive-only audit does not depend on them, on `occupancy_daily.csv` or on the figure image files. `occupancy_daily.csv` is a simulation output: it contains one row per simulated day with total pallet counts for zones A, B and C, and no SKU, store or sales fields.

## Citation and versions

Please cite the manuscript and the Zenodo archive (DOI: [10.5281/zenodo.24862521](https://doi.org/10.5281/zenodo.24862521)). This DOI covers all versions and resolves to the latest one; to refer to a particular set of files, use the version-specific DOI shown on Zenodo or the matching GitHub release tag. The existing repository license is retained; third-party data remain subject to their own terms.

## Curated package scope

The curated upload retains source code, model parameters, seed-level and aggregate results, verification reports and the archive-only audit. Existing retained files are matched to the GitHub `main` snapshot `32c9478c5fdabc545a3ee1348fd71f6e4f89787c` by Git blob hash. `PUBLIC_PACKAGE_MANIFEST.csv`, when supplied with the complete package, records SHA-256 checksums for the curated package (excluding itself), not for the entire online repository. The update manifest in the audit folder applies only to the nine-file selective update. No rights over third-party data or reproduced material are asserted; verify distribution rights before public release.
