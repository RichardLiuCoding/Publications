"""R2 check of the nested cross-validation (Referee 1, comment 1).

Re-runs the R1 benchmark code for the AlScN split schemes with counters around the scanner
calibration (PhysicsPrior.run) and every inner grid search, without changing any R1 module, and
compares the new held-out predictions with the saved R1 predictions. Records
  - how many times the scanner calibration is rebuilt per outer fold,
  - how many inner grid searches run while that calibration is held fixed,
  - whether any inner-validation condition contributed local gain fits to that calibration,
  - whether any outer held-out condition is inside the calibration universe.
Writes output/r2_inner_cv_check.json.

    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python rv_r2_inner_cv_check.py
"""
import json

import numpy as np
import pandas as pd

from rv_r2_metrics import OUT, R1, counts
import rv_benchmark as rb
import rv_run_tap300 as rr
from rv_tap300 import PhysicsPrior, build_table

EV, ROWS = [], []
_run, _fit = PhysicsPrior.run, rb.GridSearchCV.fit


def run(self, allowed, **k):
    used = [tuple(int(v) for v in x["cond"]) for x in self.local if allowed[tuple(int(v) for v in x["cond"])]]
    EV.append(("calibration", allowed.copy(), used))
    return _run(self, allowed, **k)


def fit(self, X, y, **k):
    EV.append(("inner_search", self.cv.get_n_splits(X, y, k.get("groups")), type(self.cv).__name__))
    return _fit(self, X, y, **k)


if __name__ == "__main__":
    PhysicsPrior.run = run
    rb.GridSearchCV.fit = fit
    T = build_table(); pp = PhysicsPrior(T); S = rr.schemes(T)
    cond = list(zip(T["si"].tolist(), T["di"].tolist(), T["spi"].tolist(), T["gi"].tolist()))
    res = {}
    for sc in ("block5", "speed", "setpoint", "submitted"):
        EV.clear(); how, folds = S[sc]
        P, _, prior, _ = rr.run_scheme(T, pp, how, folds, with_ablation=(sc == "block5"))
        z = np.load(R1 / f"tap300_benchmark_{sc}.npz")
        hold = z["fold_of"] >= 0
        cmp = []
        for t in P:
            y = z[t][hold]
            for k, p_new in P[t].items():
                f = (lambda a: 10 ** a[hold]) if t == "Q_align" else (lambda a: a[hold])
                a, b = f(z[f"{t}__{k}"]), f(p_new)
                ma, mb = rb.metrics(y, a), rb.metrics(y, b)
                row = dict(scheme=sc, target=t, model=k,
                           max_abs_difference_fitted_space=float(np.nanmax(np.abs(p_new - z[f"{t}__{k}"]))),
                           **{f"{c}_{n}": m[c] for c in ("MedAE", "MAE", "P90AE") for n, m in (("saved", ma), ("rerun", mb))})
                if t == "Q_align":
                    ca, cb = counts(y, a), counts(y, b)
                    row.update(missed_saved=ca["missed"], missed_rerun=cb["missed"], false_saved=ca["false"], false_rerun=cb["false"])
                cmp.append(row)
        ROWS.extend(cmp)
        pd.DataFrame(ROWS).to_csv(OUT / "r2_rerun_vs_saved.csv", index=False)
        diff = {f"{t}__{k}": float(np.nanmax(np.abs(v - z[f"{t}__{k}"]))) for t in P for k, v in P[t].items()}
        cal = [i for i, e in enumerate(EV) if e[0] == "calibration"]
        out = []
        for j, i in enumerate(cal):
            block = EV[i + 1:(cal[j + 1] if j + 1 < len(cal) else None)]
            te = folds[j]; tr = np.setdiff1d(np.arange(T["N"]), te)
            allowed, used = EV[i][1], set(EV[i][2])
            out.append(dict(outer_fold=j, scanner_calibrations=1, inner_searches_with_that_calibration=len(block),
                            inner_splits=sorted({e[1] for e in block}), inner_splitter=sorted({e[2] for e in block}),
                            local_gain_fits_used=len(used),
                            of_which_scored_training_conditions=sum(cond[c] in used for c in tr),
                            outer_heldout_conditions_in_calibration=int(sum(allowed[cond[c]] for c in te))))
        res[sc] = dict(n_outer_folds=len(folds), n_scanner_calibrations=len(cal), folds=out,
                       max_abs_difference_from_saved_R1_predictions=max(diff.values()),
                       prior_max_abs_difference=float(np.nanmax(np.abs(prior - z["prior_log10_Qalign"]))))
        print(sc, json.dumps(res[sc]), flush=True)
    json.dump(res, open(OUT / "r2_inner_cv_check.json", "w"), indent=1)
