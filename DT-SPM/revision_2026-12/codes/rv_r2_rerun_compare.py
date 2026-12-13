"""Compare the control reruns (output/reruns) with each other, with the archived R1 predictions, and with the metrics of the
first R2 rerun (r2_rerun_vs_saved.csv, predictions not kept). Writes r2_rerun_control_pairs.csv (largest prediction difference
per pair of runs), r2_rerun_control_metrics.csv (quoted quantities per run) and r2_rerun_control_calibration.csv (fitted gains
and simulated Q_align, run A against run B and C)."""
import itertools

import numpy as np
import pandas as pd

from rv_r2_metrics import MODELS, OUT, R1, SCHEMES, counts
from rv_benchmark import metrics

D = OUT / "reruns"; RUNS = [r for r in ("runA", "runB", "runC") if (D / f"{r}_info.json").exists()]
Z = {("archive", s): np.load(R1 / f"tap300_benchmark_{s}.npz") for s in SCHEMES}
Z.update({(r, s): np.load(D / f"{r}_{s}.npz") for r in RUNS for s in SCHEMES})
first = pd.read_csv(OUT / "r2_rerun_vs_saved.csv").set_index(["scheme", "target", "model"])
SCAN = ("physics", "physics_cal", "hyb_ridge", "hyb_gbm", "hyb_mlp")
pairs, mets, cal = [], [], []
for s in SCHEMES:
    m = Z[("archive", s)]["fold_of"] >= 0
    for a, b in itertools.combinations(["archive"] + RUNS, 2):
        d = lambda t, ks: max(float(np.abs(Z[(a, s)][f"{t}__{k}"][m] - Z[(b, s)][f"{t}__{k}"][m]).max()) for k in ks)
        pairs.append(dict(scheme=s, run_1=a, run_2=b, Q_align_scanner_models=d("Q_align", SCAN),
                          Q_align_data_only=d("Q_align", [k for k in MODELS if k not in SCAN]), load_proxy_all=d("Q_safety", MODELS)))
    y = Z[("archive", s)]["Q_align"][m]
    for k in SCAN:
        for r in ["archive"] + RUNS:
            p = 10 ** Z[(r, s)][f"Q_align__{k}"][m]; e = metrics(y, p); c = counts(y, p)
            mets.append(dict(scheme=s, model=k, run=r, MedAE=e["MedAE"], MAE=e["MAE"], P90AE=e["P90AE"], missed=c["missed"], false=c["false"]))
        f = first.loc[(s, "Q_align", k)]
        mets.append(dict(scheme=s, model=k, run="first R2 rerun", MedAE=f.MedAE_rerun, MAE=f.MAE_rerun, P90AE=f.P90AE_rerun, missed=f.missed_rerun, false=f.false_rerun))
    for r in RUNS[1:]:
        A, B = Z[(RUNS[0], s)], Z[(r, s)]
        q = np.abs(np.log10(np.clip(A["Q_sim_by_fold"], 1e-3, None)) - np.log10(np.clip(B["Q_sim_by_fold"], 1e-3, None)))
        cal.append(dict(scheme=s, run_1=RUNS[0], run_2=r, max_dlogP=float(np.abs(A["logP_by_fold"] - B["logP_by_fold"]).max()),
                        max_dlogI=float(np.abs(A["logI_by_fold"] - B["logI_by_fold"]).max()), max_dlog10Qsim=float(q.max()), n_changed_gt_1e3=int((q > 1e-3).sum())))
P, M, K = map(pd.DataFrame, (pairs, mets, cal))
P.to_csv(OUT / "r2_rerun_control_pairs.csv", index=False); M.to_csv(OUT / "r2_rerun_control_metrics.csv", index=False); K.to_csv(OUT / "r2_rerun_control_calibration.csv", index=False)
print(P.to_string(index=False)); print(K.to_string(index=False))
print(M[M.model.isin(["hyb_gbm", "hyb_mlp"])].round(4).to_string(index=False))
