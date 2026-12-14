# R2 additions (December 2026)

These files add the metrics requested during peer review. The R1 scripts and reference outputs are unchanged.
`rv_r2_metrics.py` refits nothing: it reads the archived R1 held-out predictions, checks that it recovers every R1 summary
value (500 AlScN and 36 grating values, relative tolerance 1e-9), and then computes the new quantities.

| Manuscript item (R2) | Script | Output |
|---|---|---|
| Table S8; Table S4, P90AE column; error values in "Predicting measurement quality" and "Predicting the interaction-load proxy" | `codes/rv_r2_metrics.py` | `output/r2_tap300_error_metrics.csv` |
| Table S6, MAE and P90AE columns | `codes/rv_r2_diagnostics.py` | `output/r2_encoder_cv_errors.csv` |
| Table S9; counts in "Predicting measurement quality" | `codes/rv_r2_metrics.py` | `output/r2_tap300_instability_counts.csv` |
| Table S5, P90 columns | `codes/rv_r2_metrics.py` | `output/r2_grating_error_metrics.csv` |
| Note 6, grating counts | `codes/rv_r2_metrics.py` | `output/r2_grating_instability_counts.csv` |
| Note 6, location of the unstable conditions and largest errors | `codes/rv_r2_diagnostics.py` | `output/r2_unstable_conditions.csv`, `r2_largest_errors.csv`, `log_r2_diagnostics.txt` |
| Note 6, paired bootstrap intervals | `codes/rv_r2_paired_mae.py` | `output/r2_paired_vs_gbm_ctrl.csv` |
| Methods and Note 2, inner cross-validation; Note 6, rerun statement | `codes/rv_r2_inner_cv_check.py` (about 5 min) | `output/r2_inner_cv_check.json`, `r2_rerun_vs_saved.csv` |
| Software of the machine that ran R2 (not meant to be rerun) | `codes/rv_r2_environment.py` | `output/r2_environment.json` |
| Note 6, agreement between reruns | `codes/rv_r2_rerun_control.py` (about 4 min per run), `codes/rv_r2_rerun_compare.py` | `output/reruns/`, `output/r2_rerun_control_*.csv` |
| Note 6, "the comparisons stated in the main text also hold" | `codes/rv_r2_rerun_claims.py` | `output/r2_rerun_claims.csv` |
| Methods, Step 3a; Note 3; Table S1, grating reference condition | `codes/rv_r2_grating_reference_check.py` (about 20 s) | `output/r2_grating_reference_*.csv`, `.json` |
| Note 6, scanner sensitivity | `codes/rv_r2_scanner_sensitivity.py` (about 1 min) | `output/r2_scanner_sensitivity.csv` |

Not used in the manuscript: `r2_threshold_sensitivity.csv` (counts at 10 to 200 nm).

Run from `revision_2026-12/codes` in the pinned environment of `README.md`, with the dataset installed. The scripts overwrite the files in
`output/`. To compare a rerun with the shipped files, copy `output/` first. `verify_package.py` reports any shipped file that changed.

```bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python rv_r2_metrics.py > ../output/log_r2_metrics.txt
python rv_r2_diagnostics.py > ../output/log_r2_diagnostics.txt
python rv_r2_paired_mae.py
python rv_r2_inner_cv_check.py > ../output/log_r2_inner_cv_check.txt
python rv_r2_scanner_sensitivity.py
for r in runA runB runC; do python rv_r2_rerun_control.py $r; done
python rv_r2_rerun_compare.py
python rv_r2_rerun_claims.py
python rv_r2_grating_reference_check.py > ../output/log_r2_grating_reference_check.txt
```

An unstable condition has Q_align > 50 nm, the runaway threshold of the manuscript (`INSTABILITY_DEFINITION.md`).

## Reruns of the R1 benchmark, 12 December 2026

Three control runs with the thread settings of the R1 driver (A, B, and C, the last with an empty numba cache) are bit-identical to each
other, including the fitted gains and the simulated Q_align of every fold. Their metrics equal those of an earlier rerun the same day.
All four were made under macOS 27.2.1. They differ from the archived R1 predictions for the Q_align models that use the scanner
simulation (largest difference 2.7 in log10 units, for one condition at withheld setpoints). All controls-only, controls + FD and
load-proxy predictions match the archive (within 1e-12). The archived run and the verification run of 30 September 2026 were both made under
macOS 26.6.2 and are bit-identical. Code, inputs and package versions are the same. The operating system is therefore the known
difference between the two sets of runs. It was not varied separately on one machine.

The simulated Q_align of 24 to 43 of about 720 training conditions per fold changes by more than 0.001 in log10 units when log10 P and
log10 I are shifted by 1e-9. The manuscript tables use the archived predictions.

## Grating reference profile

The R1 benchmark reads the period and phase of the design square wave from measured condition 9 in every fold. Condition 9 is a training
condition in the submitted and chronological splits and is held out in fold 0 of the five-fold split. With period and phase taken
instead from the training condition with the lowest measured Q_align (condition 0), the pooled five-fold Q_align MAE changes from 10.10 to
8.53 nm (physics) and from 13.88 to 12.37 nm (hybrid), and the mean line RMSE of the physics model from 50.6 to 55.2 nm. The three paired
Q_align intervals include zero in both cases. The line-RMSE interval for physics minus hybrid stays above zero ([23.9, 28.4] and [24.7, 30.1] nm). One condition (6) accounts for most of the change. The archived local gain fits used
the same profile and were not refitted in this check. The manuscript tables use the archived values.
