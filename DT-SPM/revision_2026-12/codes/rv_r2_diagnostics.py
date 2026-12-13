"""R2 diagnostics for the revision notes (nothing here is printed in the manuscript tables).

1. Where the measured unstable conditions (Q_align > 50 nm) sit in control space.
2. Sensitivity of the missed/false counts to the threshold.
3. The largest absolute errors of each model, to show what drives the mean.
4. MAE and P90 of the encoder cross-validation (Table S6), computed but not added to the SI.
Writes r2_unstable_conditions.csv, r2_threshold_sensitivity.csv, r2_encoder_cv_errors.csv.
"""
import numpy as np
import pandas as pd

from rv_r2_metrics import MODELS, OUT, R1, ROOT, SCHEMES, counts

b = np.load(ROOT / "output" / "dt_controller_fit_figures" / "figure_45_expscan_data_bundle.npz", allow_pickle=False)
z = {s: np.load(R1 / f"tap300_benchmark_{s}.npz") for s in SCHEMES}
y = z["block5"]["Q_align"]
T = pd.DataFrame(dict(scan_speed=b["scan_speed"], drive_nm=b["drive"], setpoint=b["setpoint"], igain=b["igain"], Q_align_nm=y,
                      pred_gbm_ctrl_block5=10 ** z["block5"]["Q_align__gbm_ctrl"], fold_block5=z["block5"]["fold_of"],
                      fold_speed=z["speed"]["fold_of"], fold_setpoint=z["setpoint"]["fold_of"]))
U = T[T.Q_align_nm > 50].sort_values("Q_align_nm"); U.to_csv(OUT / "r2_unstable_conditions.csv", index=False)
for c in ("scan_speed", "setpoint", "igain", "drive_nm"):
    print(c, {round(float(k), 3): int(v) for k, v in U[c].value_counts().sort_index().items()},
          "| all:", {round(float(k), 3): int(v) for k, v in T[c].value_counts().sort_index().items()})
print("measured Q_align around the threshold:", np.round(np.sort(y[(y > 10)]), 1))
rows = []
for thr in (10., 20., 30., 50., 100., 200.):
    for s in SCHEMES:
        m = z[s]["fold_of"] >= 0
        for k in MODELS:
            rows.append(dict(threshold_nm=thr, scheme=s, model=k, **counts(y[m], 10 ** z[s][f"Q_align__{k}"][m], thr)))
D = pd.DataFrame(rows); D.to_csv(OUT / "r2_threshold_sensitivity.csv", index=False)
print(D[D.model.isin(["gbm_ctrl", "knn_ctrl", "hyb_gbm"])].pivot_table(index=["scheme", "model"], columns="threshold_nm", values=["n_unstable", "missed", "false"]).to_string())
for s in SCHEMES:
    m = z[s]["fold_of"] >= 0
    for k in MODELS:
        e = np.sort(np.abs(10 ** z[s][f"Q_align__{k}"][m] - y[m]))[::-1]
        print(s, k, "largest errors", np.round(e[:3], 0), "share of summed error from truly unstable", round(float(np.abs(10 ** z[s][f"Q_align__{k}"][m] - y[m])[y[m] > 50].sum() / e.sum()), 3))

# cell occupancy: the unstable conditions in the (slowest speed, lowest gain) cell
cell = (T.scan_speed == T.scan_speed.min()) & (T.igain == T.igain.min())
print("conditions at the slowest speed and lowest gain:", int(cell.sum()), "| unstable among them:", int((cell & (T.Q_align_nm > 50)).sum()),
      "| unstable elsewhere:", int((~cell & (T.Q_align_nm > 50)).sum()))
tr = {s: [int(((z[s]["fold_of"] != f) & (y > 50)).sum()) for f in np.unique(z[s]["fold_of"][z[s]["fold_of"] >= 0])] for s in SCHEMES}
te = {s: [int(((z[s]["fold_of"] == f) & (y > 50)).sum()) for f in np.unique(z[s]["fold_of"][z[s]["fold_of"] >= 0])] for s in SCHEMES}
print("unstable conditions in training, per fold:", tr); print("unstable conditions in test, per fold:", te)

E = []
for sysname in ("tap300", "multi75"):
    c = np.load(R1 / f"step2_cv_{sysname}" / "cv_predictions.npz")
    for j, a in enumerate(c["vocab"]):
        m = np.isfinite(c["target"][:, j])
        if m.any():
            e = np.abs(c["pred_phys"][m, j] - c["target"][m, j])
            E.append(dict(system=sysname, anchor=str(a), n=int(m.sum()), MedAE=np.median(e), MAE=e.mean(), P90AE=np.percentile(e, 90)))
pd.DataFrame(E).to_csv(OUT / "r2_encoder_cv_errors.csv", index=False)

# how much of each summed Q_align error comes from the three largest errors
rows = []
for s in SCHEMES:
    m = z[s]["fold_of"] >= 0
    for k in MODELS:
        e = np.sort(np.abs(10 ** z[s][f"Q_align__{k}"][m] - y[m]))[::-1]
        rows.append(dict(scheme=s, model=k, max_error_nm=e[0], second_nm=e[1], third_nm=e[2], share_top3=e[:3].sum() / e.sum()))
pd.DataFrame(rows).to_csv(OUT / "r2_largest_errors.csv", index=False)

# software record of the R2 runs, compared with the R1 lock file
import importlib.metadata as im, json, platform, sys
lock = next(p for p in (ROOT / "revision_2026-09" / "environment" / "requirements-lock.txt", ROOT / "environment" / "requirements-lock.txt") if p.exists())
want = dict(l.strip().split("==") for l in open(lock) if "==" in l and not l.startswith("#"))
have = {k: im.version(k) for k in want}
json.dump(dict(python=sys.version.split()[0], macos=platform.mac_ver()[0], machine=platform.machine(), packages_in_lock=len(want),
               differences_from_lock={k: [want[k], have[k]] for k in want if want[k] != have[k]}, packages=have),
          open(OUT / "r2_environment.json", "w"), indent=1)
