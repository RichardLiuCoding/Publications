"""Why the scanner-dependent Q_align rows move between machines (R2 diagnostic, not in the manuscript).

For the blocked scheme, the scanner of each outer fold is simulated twice: with the fitted controller gains
and with log10 P and log10 I shifted by 1e-9 (far below any fitting tolerance). Conditions whose simulated
Q_align changes by more than 1e-3 in log10 units are counted. Writes output/r2_scanner_sensitivity.csv.
"""
import numpy as np
import pandas as pd

from rv_r2_metrics import OUT, R1
import rv_run_tap300 as rr
from rv_common import center_line, q_align, simulate
from rv_tap300 import PhysicsPrior, allowed_from_heldout, build_table

T = build_table(); pp = PhysicsPrior(T); r = T["raw"]
how, folds = rr.schemes(T)["block5"]
saved = np.load(R1 / "tap300_benchmark_block5.npz")["prior_log10_Qalign"]
rows = []
for f, te in enumerate(folds):
    a = pp.run(allowed_from_heldout(T, te, how))
    q = np.log10(np.clip(a["Q_sim"], 1e-3, None)); p = np.empty(T["N"])
    for c in range(T["N"]):
        i, j, k = T["si"][c], T["di"][c], T["spi"][c]
        o = simulate(pp.scanner, pp._fd_table(j), a["h_ref"], r["drive_exp"][j], r["setpoint_exp"][k], r["scan_rate"][i],
                     10 ** (a["logP"][c] + 1e-9), 10 ** (a["logI"][c] + 1e-9))
        p[c] = np.log10(max(q_align(center_line(o["trace"]["d_hat"]), center_line(o["retrace"]["d_hat"])), 1e-3))
    tr = np.setdiff1d(np.arange(T["N"]), te); d = np.abs(p - q)
    rows.append(dict(outer_fold=f, n_train=tr.size, train_changed_gt_1e3=int((d[tr] > 1e-3).sum()), train_max_change=d[tr].max(),
                     n_test=te.size, test_changed_gt_1e3=int((d[te] > 1e-3).sum()), test_max_change=d[te].max(),
                     heldout_prior_vs_saved_R1_max=float(np.abs(q[te] - saved[te]).max()),
                     median_simulated_Q_of_changed_nm=float(np.median(10 ** q[d > 1e-3])) if (d > 1e-3).any() else np.nan))
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(OUT / "r2_scanner_sensitivity.csv", index=False)
