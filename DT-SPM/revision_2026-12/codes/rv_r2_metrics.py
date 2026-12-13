"""R2 metrics (revision 2026-12): MAE, 90th-percentile absolute error and instability counts.

Nothing is refitted. The script reads the held-out predictions saved by the R1 benchmark
(revision_2026-09/output/tap300_benchmark_<scheme>.npz, grating_benchmark.npz), recomputes
every metric with the R1 functions, and stops if any recomputed value differs from the R1
summary files.

Instability definition (from the R1 manuscript, "Predicting measurement quality"):
  a condition is unstable when Q_align > 50 nm.
The same fixed threshold is applied to the measured Q_align and to each held-out prediction.
  missed : measured unstable, predicted stable
  false  : measured stable, predicted unstable

    python rv_r2_metrics.py        # writes to ../output

The R1 outputs are found in the project tree or in reference/revised/output of the released package.
Set DTSPM_R1_OUTPUT to read them from another directory.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "revision_2026-09" / "codes"))

from rv_benchmark import metrics                     # noqa: E402  (R1 metric definitions)
from rv_common import line_rmse, q_align             # noqa: E402

R1 = Path(os.environ.get("DTSPM_R1_OUTPUT") or next(
    (p for p in (ROOT / "revision_2026-09" / "output",           # project tree
                 ROOT / "reference" / "revised" / "output")      # released package with the R1 dataset installed
     if (p / "tap300_benchmark_summary.csv").exists()), ROOT / "revision_2026-09" / "output"))
OUT = HERE.parent / "output"
BUNDLE = ROOT / "output" / "calibration_grating_v2_figures" / "figure_45_data_bundle.npz"

THRESHOLD_NM = 50.0
SCHEMES = ("block5", "speed", "setpoint", "submitted")
MODELS = ("median", "physics", "physics_cal", "knn_ctrl", "ridge_ctrl", "gbm_ctrl",
          "ridge_ctrl_fd", "gbm_ctrl_fd", "hyb_ridge", "hyb_gbm", "hyb_mlp")


def close(a, b):
    return (np.isnan(a) and np.isnan(b)) or np.isclose(a, b, rtol=1e-9, atol=1e-12)


def counts(y, p, thr=THRESHOLD_NM):
    assert np.isfinite(y).all() and np.isfinite(p).all(), "non-finite value would be miscounted"
    t, q = y > thr, p > thr
    return dict(n=int(y.size), n_unstable=int(t.sum()), n_stable=int((~t).sum()),
                detected=int((t & q).sum()), missed=int((t & ~q).sum()),
                false=int((~t & q).sum()), predicted_unstable=int(q.sum()))


def tap300():
    ref = pd.read_csv(R1 / "tap300_benchmark_summary.csv")
    M, C, checked = [], [], 0
    for sc in SCHEMES:
        z = np.load(R1 / f"tap300_benchmark_{sc}.npz")
        m = z["fold_of"] >= 0                                  # scored (held-out) conditions
        for t in ("Q_align", "Q_safety"):
            y = z[t][m]
            for k in [f.split("__")[1] for f in z.files if f.startswith(t + "__")]:
                p = z[f"{t}__{k}"][m]
                p = 10 ** p if t == "Q_align" else p           # Q_align models are fitted in log10
                r = metrics(y, p)
                old = ref[(ref.scheme == sc) & (ref.target == t) & (ref.model == k)]
                assert len(old) == 1
                for c in ("n", "MAE", "MedAE", "P90AE", "rho"):
                    assert close(r[c], float(old.iloc[0][c])), (sc, t, k, c, r[c], old.iloc[0][c])
                    checked += 1
                M.append(dict(scheme=sc, target=t, model=k, n=r["n"], MedAE=r["MedAE"],
                              MAE=r["MAE"], P90AE=r["P90AE"], rho=r["rho"]))
                if t == "Q_align":
                    C.append(dict(scheme=sc, model=k, threshold_nm=THRESHOLD_NM, **counts(y, p)))
    return pd.DataFrame(M), pd.DataFrame(C), checked


def grating():
    ref = json.load(open(R1 / "grating_benchmark.json"))
    g = np.load(R1 / "grating_benchmark.npz")
    te = np.load(BUNDLE, allow_pickle=True)["traces_exp"]
    M, C, checked = [], [], 0
    for s in ("submitted", "cv5", "chrono"):
        idx = g[f"{s}__idx"]; y = g["q_exp"][idx]
        for k in ("physics", "data", "hybrid"):
            P = g[f"{s}__pred_{k}"]
            q = np.array([q_align(P[i, 0], P[i, 1]) for i in idx])
            e = np.abs(q - y)
            l = np.array([0.5 * (line_rmse(P[i, 0], te[i, 0]) + line_rmse(P[i, 1], te[i, 1])) for i in idx])
            r = dict(Q_MAE=e.mean(), Q_MedAE=np.median(e), line_RMSE_median=np.median(l), line_RMSE_mean=l.mean())
            for c, v in r.items():
                assert close(v, ref[s][k][c]), (s, k, c, v, ref[s][k][c])
                checked += 1
            M.append(dict(split=s, model=k, n=int(idx.size), **r, Q_P90AE=np.percentile(e, 90),
                          line_RMSE_P90=np.percentile(l, 90)))
            C.append(dict(split=s, model=k, threshold_nm=THRESHOLD_NM, **counts(y, q)))
    return pd.DataFrame(M), pd.DataFrame(C), checked


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m, c, n1 = tap300()
    gm, gc, n2 = grating()
    m.to_csv(OUT / "r2_tap300_error_metrics.csv", index=False)
    c.to_csv(OUT / "r2_tap300_instability_counts.csv", index=False)
    gm.to_csv(OUT / "r2_grating_error_metrics.csv", index=False)
    gc.to_csv(OUT / "r2_grating_instability_counts.csv", index=False)
    json.dump(dict(threshold_nm=THRESHOLD_NM, rule="unstable if Q_align > threshold (measured and predicted)",
                   r1_values_recomputed_and_matched=dict(tap300=n1, grating=n2), relative_tolerance=1e-9),
              open(OUT / "r2_reproduction_check.json", "w"), indent=1)
    with pd.option_context("display.width", 220, "display.max_rows", 500):
        print(f"R1 values recomputed and matched: {n1} (AlScN) + {n2} (grating)")
        print(m[m.model.isin(MODELS)].round(4).to_string(index=False))
        print(c[c.model.isin(MODELS)].to_string(index=False))
        print(gm.round(3).to_string(index=False)); print(gc.to_string(index=False))


if __name__ == "__main__":
    main()
