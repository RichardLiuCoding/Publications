"""Paired speed-drive block bootstrap of Q_align MAE, MedAE differences from the controls-only GBM (blocked scheme),
with the R1 function rv_benchmark.block_bootstrap. Writes output/r2_paired_vs_gbm_ctrl.csv."""
import numpy as np
import pandas as pd

from rv_r2_metrics import MODELS, OUT, R1
from rv_benchmark import block_bootstrap

rows = []
for sc in ("block5", "submitted"):
    z = np.load(R1 / f"tap300_benchmark_{sc}.npz"); m = z["fold_of"] >= 0
    y = z["Q_align"][m]; P = {k: 10 ** z[f"Q_align__{k}"][m] for k in MODELS}
    b = block_bootstrap(y, P, z["group"][m], ref="gbm_ctrl")
    for k in MODELS:
        d = np.abs(P[k] - y).mean() - np.abs(P["gbm_ctrl"] - y).mean()
        rows.append(dict(scheme=sc, model=k, dMAE=d, dMAE_lo=b[k]["dMAE_vs_gbm_ctrl_CI"][0], dMAE_hi=b[k]["dMAE_vs_gbm_ctrl_CI"][1],
                         dMedAE_lo=b[k]["dMedAE_vs_gbm_ctrl_CI"][0], dMedAE_hi=b[k]["dMedAE_vs_gbm_ctrl_CI"][1]))
d = pd.DataFrame(rows); d.to_csv(OUT / "r2_paired_vs_gbm_ctrl.csv", index=False); print(d.round(3).to_string(index=False))
