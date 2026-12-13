"""R2 check of the grating reference topography in the five-fold split.

The R1 benchmark takes the period and phase of the design square wave from measured condition 9 for every fold. Condition 9 is a
training condition in the submitted and chronological splits and is held out in one fold of the five-fold split. This script repeats
that fold with the period and phase read from a condition of its training set and compares the fold and the pooled split with the archive.

Rule fixed before running: the primary replacement is the training condition with the lowest measured Q_align (cleanest
trace-retrace pair). Every other distinct (period, phase) found in the training set is also run, to show the spread.
The archived local gain fits are kept. They were made with the same reference profile, so that dependence is not tested here.
Writes output/r2_grating_reference_check.csv, r2_grating_reference_conditions.csv and r2_grating_reference_effect.json. R1 outputs are only read.
"""
import json
import sys
import time

import numpy as np
import pandas as pd
from joblib import load
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

from rv_r2_metrics import BUNDLE, OUT, R1, ROOT
from rv_common import line_rmse, q_align
from rv_grating import center, gain_map, scanner_setup

sys.path.insert(0, str(ROOT))
from codes.cali_v2_synthetic_grating import build_synthetic_grating, detect_period_pixels, detect_phase_pixels  # noqa: E402

z = np.load(BUNDLE, allow_pickle=True); arch = np.load(R1 / "grating_benchmark.npz")
te_, drive, sp, ig, h9 = z["traces_exp"], z["drive_exp"], z["setpoint_exp"], z["igain_exp"], z["h_truth"]
N = te_.shape[0]; q = np.array([q_align(a[0], a[1]) for a in te_])
local = load(ROOT / "calibration_cache" / "calibration_grating_v2" / "local_PI_fits_multi.joblib")
sc, cfg, run_line, get_h = scanner_setup(); tables = {}


def detr(line):
    x = np.arange(line.size, dtype=float); s, b = np.polyfit(x, line, 1); d = line - (s * x + b)
    return d - np.nanmin(d)


def ref(c):
    l = detr(te_[c, 0]); p = detect_period_pixels(l); return p, detect_phase_pixels(l, p)


wave = lambda p, f: build_synthetic_grating(n_pix=256, plateau_height=100.0, period_px=p, duty_cycle=0.5, phase_px=f, edge_smooth_sigma=1.5)


def simulate(h, P, I):
    out = np.zeros_like(te_)
    for i in range(N):
        k = round(float(drive[i]), 6)
        if k not in tables:
            tables[k] = sc.prepare_fd_table_for_drive(float(drive[i]), n_d=cfg.fd_n_d)
        a, b = get_h(run_line(sc, h, drive_nm=float(drive[i]), setpoint=float(sp[i]), scan_speed_hat=1.0, P=float(P[i]), I=float(I[i]), cfg=cfg, fd_table=tables[k]))
        n = min(len(a), 256); out[i, 0, :n] = a[:n]; out[i, 1, :n] = b[:n]
    return out


A0 = np.array([float(sc.get_A0_hat(float(d))) for d in drive]); lg = np.log10(np.maximum(ig, 1e-12))
X = np.c_[drive, sp, ig, lg, A0, np.log10(A0), drive * sp, drive * lg, sp * lg, A0 * sp]; Y = (center(te_[:, 0]), center(te_[:, 1]))


def fold(te, h):
    """One outer fold, as in rv_grating.main()."""
    tr = np.setdiff1d(np.arange(N), te); P, I, _ = gain_map(local, set(tr.tolist()), drive, sp, ig)
    dt = center(simulate(h, P, I).reshape(N * 2, -1)).reshape(te_.shape); poly, ss = PolynomialFeatures(2, include_bias=False), StandardScaler()
    Xtr = ss.fit_transform(poly.fit_transform(X[tr])); Xte = ss.transform(poly.transform(X[te])); o = {k: np.full_like(te_, np.nan) for k in ("physics", "hybrid")}
    for d in (0, 1):
        o["physics"][te, d] = dt[te, d]
        o["hybrid"][te, d] = dt[te, d] + Ridge(alpha=10.0).fit(Xtr, (Y[d] - dt[:, d])[tr]).predict(Xte)
    return o


def score(p, idx):
    e = np.abs(np.array([q_align(p[i, 0], p[i, 1]) for i in idx]) - q[idx])
    l = np.array([0.5 * (line_rmse(p[i, 0], te_[i, 0]) + line_rmse(p[i, 1], te_[i, 1])) for i in idx])
    return dict(Q_MAE=e.mean(), Q_MedAE=np.median(e), Q_P90AE=np.percentile(e, 90), line_median=np.median(l), line_mean=l.mean(), line_P90=np.percentile(l, 90))


perm = np.random.default_rng(7).permutation(N); folds = [np.sort(perm[k::5]) for k in range(5)]; te = next(f for f in folds if 9 in f)
tr = np.setdiff1d(np.arange(N), te); allidx = np.concatenate(folds)
assert np.allclose(wave(*ref(9)), h9), "condition 9 does not rebuild the archived profile"
R = pd.DataFrame([dict(condition=c, in_fold_training=c in tr, Q_align_nm=q[c], period_px=ref(c)[0], phase_px=ref(c)[1]) for c in range(N)])
R.to_csv(OUT / "r2_grating_reference_conditions.csv", index=False)
prim = int(tr[np.argmin(q[tr])]); pairs = R[R.in_fold_training].groupby(["period_px", "phase_px"]).condition.agg(["size", "min"]).reset_index()
print("condition 9:", ref(9), "| primary:", prim, ref(prim), f"Q_align {q[prim]:.2f} nm | distinct training pairs:", len(pairs)); print(pairs.to_string(index=False), flush=True)
jobs = [("condition 9 (rerun of the archived setting)", ref(9), 9), ("primary: cleanest training condition", ref(prim), prim)]
jobs += [("other training condition", (int(r.period_px), int(r.phase_px)), int(r["min"])) for _, r in pairs.iterrows() if (int(r.period_px), int(r.phase_px)) not in (ref(9), ref(prim))]
rows, t0, KEEP = [], time.time(), {}
for k in ("physics", "hybrid"):
    a = arch[f"cv5__pred_{k}"]
    for s, i in (("fold", te), ("pooled", allidx)):
        rows.append(dict(setting="archive", condition=9, period_px=ref(9)[0], phase_px=ref(9)[1], model=k, scope=s, **score(a, i)))
for name, (p, f), c in jobs:
    if time.time() - t0 > 780:
        print("time budget reached; remaining pairs not run:", name, p, f); break
    o = fold(te, wave(p, f))
    for k in o:
        full = arch[f"cv5__pred_{k}"].copy(); full[te] = o[k][te]
        if not name.startswith("other"):
            KEEP[(name.split(":")[0].split(" (")[0], k)] = full
        for s, i in (("fold", te), ("pooled", allidx)):
            rows.append(dict(setting=name, condition=c, period_px=p, phase_px=f, model=k, scope=s, **score(full, i)))
    pd.DataFrame(rows).to_csv(OUT / "r2_grating_reference_check.csv", index=False)
D = pd.DataFrame(rows)
with pd.option_context("display.width", 250):
    print(f"{time.time() - t0:.0f} s"); print(D[D.setting != "other training condition"].round(3).to_string(index=False))
    o = D[D.setting == "other training condition"]
    print("other pairs, pooled, min and max:"); print(o[o.scope == "pooled"].groupby("model")[["Q_MAE", "Q_MedAE", "Q_P90AE", "line_median", "line_mean", "line_P90"]].agg(["min", "max"]).round(2).to_string())

# what drives the shift: per-condition errors, instability counts and the paired intervals of Table S5
for k in ("physics", "data", "hybrid"):
    KEEP[("archive", k)] = arch[f"cv5__pred_{k}"]
KEEP[("primary", "data")] = KEEP[("condition 9", "data")] = KEEP[("archive", "data")]
Qp = {k: np.array([q_align(a[0], a[1]) for a in v]) for k, v in KEEP.items()}
eff = {"max_abs_line_difference_rerun_vs_archive_nm": {k: float(np.nanmax(np.abs(KEEP[("condition 9", k)] - KEEP[("archive", k)]))) for k in ("physics", "hybrid")}}
for tag in ("archive", "primary"):
    e = {k: np.abs(Qp[(tag, k)] - q)[allidx] for k in ("physics", "data", "hybrid")}
    l = {k: np.array([0.5 * (line_rmse(KEEP[(tag, k)][i, 0], te_[i, 0]) + line_rmse(KEEP[(tag, k)][i, 1], te_[i, 1])) for i in allidx]) for k in e}; b = np.random.default_rng(3); B = []
    for _ in range(20000):
        ii = b.integers(0, allidx.size, allidx.size)                          # same draws as rv_grating.main()
        B.append([e["physics"][ii].mean() - e["hybrid"][ii].mean(), e["data"][ii].mean() - e["hybrid"][ii].mean(), e["physics"][ii].mean() - e["data"][ii].mean(),
                  np.median(l["physics"][ii]) - np.median(l["hybrid"][ii]), np.median(l["data"][ii]) - np.median(l["hybrid"][ii])])
    B = np.array(B)
    eff[tag] = dict(line_RMSE_median={k: float(np.median(v)) for k, v in l.items()}, line_RMSE_mean={k: float(v.mean()) for k, v in l.items()}, Q_MAE={k: float(v.mean()) for k, v in e.items()},
                    paired_95CI={n: [float(np.percentile(B[:, j], 2.5)), float(np.percentile(B[:, j], 97.5))] for j, n in enumerate(("Q_MAE phys-hyb", "Q_MAE data-hyb", "Q_MAE phys-data", "lineRMSE_med phys-hyb", "lineRMSE_med data-hyb"))},
                    missed={k: int(((q > 50) & ~(Qp[(tag, k)] > 50)).sum()) for k in e}, false={k: int((~(q > 50) & (Qp[(tag, k)] > 50)).sum()) for k in e})
eff["largest_changes_in_fold"] = [dict(condition=int(c), measured=float(q[c]), **{f"{k}_{t}": float(Qp[(t, k)][c]) for k in ("physics", "hybrid") for t in ("archive", "primary")})
                                  for c in sorted(te, key=lambda c: -abs(Qp[("archive", "physics")][c] - Qp[("primary", "physics")][c]))[:4]]
json.dump(eff, open(OUT / "r2_grating_reference_effect.json", "w"), indent=1); print(json.dumps(eff, indent=1))
