"""Recompute, on the archive and on each control rerun, every comparison that the main text and SI Note 6 state about the
scanner-dependent Q_align models. Writes output/r2_rerun_claims.csv (one row per comparison and run)."""
import numpy as np
import pandas as pd

from rv_r2_metrics import OUT, R1, SCHEMES, counts
from rv_benchmark import block_bootstrap, metrics

RUNS = ("archive", "runA", "runB", "runC"); rows = []
for r in RUNS:
    Z = {}
    for s in SCHEMES:
        a = np.load(R1 / f"tap300_benchmark_{s}.npz"); m = a["fold_of"] >= 0
        z = a if r == "archive" else np.load(OUT / "reruns" / f"{r}_{s}.npz")
        Z[s] = (a["Q_align"][m], {k.split("__")[1]: 10 ** z[k][m] for k in z.files if k.startswith("Q_align__") and not k.endswith("mlp_seeds")}, a["group"][m])
    E = {s: {k: metrics(y, p) for k, p in P.items()} for s, (y, P, g) in Z.items()}
    N = {s: {k: counts(y, p) for k, p in P.items()} for s, (y, P, g) in Z.items()}
    def add(name, ok, values): rows.append(dict(run=r, comparison=name, holds=bool(ok), values=values))
    B = E["block5"]; g = "gbm_ctrl"
    for c in ("MedAE", "P90AE"):
        for k in ("median", "physics", "gbm_ctrl_fd", "ridge_ctrl_fd", "hyb_gbm", "hyb_mlp"):
            add(f"blocks: controls-only GBM lower than {k}, {c}", B[g][c] < B[k][c], f"{B[g][c]:.4f} vs {B[k][c]:.4f}")
    for k in ("hyb_ridge", "hyb_gbm", "hyb_mlp"):
        add(f"blocks: {k} does not improve on controls-only GBM, MedAE", B[k]["MedAE"] >= B[g]["MedAE"], f"{B[k]['MedAE']:.4f} vs {B[g]['MedAE']:.4f}")
    add("blocks: MAE of GBM residual and kNN below controls-only GBM", B["hyb_gbm"]["MAE"] < B[g]["MAE"] and B["knn_ctrl"]["MAE"] < B[g]["MAE"],
        f"hyb_gbm {B['hyb_gbm']['MAE']:.1f}, knn {B['knn_ctrl']['MAE']:.1f}, gbm_ctrl {B[g]['MAE']:.1f}")
    for s, ks in (("block5", ("hyb_gbm", "knn_ctrl")), ("submitted", ("hyb_gbm",))):
        y, P, grp = Z[s]; K = ("median", "physics", "physics_cal", "knn_ctrl", "ridge_ctrl", "gbm_ctrl", "ridge_ctrl_fd", "gbm_ctrl_fd", "hyb_ridge", "hyb_gbm", "hyb_mlp")
        b = block_bootstrap(y, {k: P[k] for k in K}, grp, ref=g)
        for k in ks:
            lo, hi = b[k][f"dMAE_vs_{g}_CI"]; d = E[s][k]["MAE"] - E[s][g]["MAE"]
            add(f"{s}: MAE interval of {k} - controls-only GBM " + ("includes zero" if s == "block5" else "excludes zero (lower)"),
                lo < 0 < hi if s == "block5" else hi < 0, f"{d:.1f} [{lo:.1f}, {hi:.1f}]")
    K = ("median", "physics", "physics_cal", "knn_ctrl", "ridge_ctrl", "gbm_ctrl", "ridge_ctrl_fd", "gbm_ctrl_fd", "hyb_ridge", "hyb_gbm", "hyb_mlp")
    add("speed: every model misses all 41", all(N["speed"][k]["missed"] == 41 for k in K), str([N["speed"][k]["missed"] for k in K]))
    q = ("median", "physics", "physics_cal", "ridge_ctrl", "ridge_ctrl_fd", "hyb_ridge")
    add("all splits: ridge-type, physics-only and median models identify none", all(N[s][k]["detected"] == 0 for s in SCHEMES for k in q), str({s: [N[s][k]["detected"] for k in q] for s in SCHEMES}))
    d = {(s, k): N[s][k]["detected"] for s in ("block5", "setpoint") for k in ("knn_ctrl", "gbm_ctrl", "gbm_ctrl_fd", "hyb_gbm", "hyb_mlp")}
    add("blocks, setpoint: other models identify 16 to 37 of 41", min(d.values()) >= 16 and max(d.values()) <= 37, f"{min(d.values())} to {max(d.values())}")
    add("blocks: deterministic twin identifies none and gives 39 false alarms", N["block5"]["physics"]["detected"] == 0 and N["block5"]["physics"]["false"] == 39, f"{N['block5']['physics']['detected']} detected, {N['block5']['physics']['false']} false")
    add("all splits: every Q_align MAE at least tens of nm", min(E[s][k]["MAE"] for s in SCHEMES for k in K) > 20, f"min {min(E[s][k]['MAE'] for s in SCHEMES for k in K):.1f}")
    w = max(((s, k) for s in SCHEMES for k in K), key=lambda t: E[t[0]][t[1]]["MAE"]); y, P, _ = Z["setpoint"]; e = np.sort(np.abs(P["hyb_mlp"] - y))[::-1]
    add("largest MAE is the MLP residual at withheld setpoints, mostly from three predictions", w == ("setpoint", "hyb_mlp") and e[:3].sum() / e.sum() > 0.5, f"largest {w}, top-3 share {e[:3].sum() / e.sum():.2f}")
D = pd.DataFrame(rows); D.to_csv(OUT / "r2_rerun_claims.csv", index=False)
T = D.pivot(index="comparison", columns="run", values="holds"); print(T.to_string()); print()
print(D[D.run.isin(["archive", "runA"])].pivot(index="comparison", columns="run", values="values").to_string())
