# Archive-only reproducibility audit

This selective GitHub update uses the existing seed-level research results. No demand data, SKU records, pallet flows, assignment events, private working directories, or new simulations are added. The CSV and environment evidence here was produced in a prior local audit of the journal supplementary package, not by downloading the full online repository. The script is adapted to the existing repository layout; it omits figure/workbook export checks because the required daily matrices and other intermediate files are not included in this update.

The preceding audit recalculated 348 paired statistical comparisons at stored precision, as well as the 63 displayed entries of the overflow-distribution table (7 policies). Across four summary files, 41 t-based confidence interval endpoints differed by at most 0.0003 KPI units at reported precision; the cause has not been established. The original results were retained. The synthetic fixture reported 100 PASS, 0 FAIL and 8 NOT_EXERCISED; the latter are not successful tests. Neither end-to-end demand regeneration nor external warehouse validation is established.

From the repository root, install the dependencies in `02_Source_Code/requirements.txt` and run:

```sh
python 07_Reproducibility_Audit/audit_reproducibility.py --out ../frostflow_audit_output
```

`UPDATE_MANIFEST.csv` verifies only the files added/replaced in this update (excluding itself); it is not a complete repository manifest. The script works in a temporary directory and outputs audit evidence outside the archived source/results. Original research source and saved values are not modified. Review the original source-data terms and the applicable journal anonymity requirements before publication.
