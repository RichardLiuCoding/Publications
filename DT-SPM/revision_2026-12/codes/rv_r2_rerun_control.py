"""R2 control: run the unchanged R1 AlScN benchmark once and save its predictions.

    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python rv_r2_rerun_control.py <run name>

Calls rv_run_tap300.run_scheme as the R1 driver does. Writes output/reruns/<run name>_<scheme>.npz with the held-out
predictions, the MLP seed predictions, and the full-grid simulated Q_align of every outer fold (training conditions included).
"""
import json
import os
import platform
import sys
import time

import numpy as np

from rv_r2_metrics import OUT
import rv_run_tap300 as rr
from rv_tap300 import PhysicsPrior, build_table

name = sys.argv[1]; D = OUT / "reruns"; D.mkdir(parents=True, exist_ok=True)
FULL = []
_run = PhysicsPrior.run


def run(self, allowed, **k):
    r = _run(self, allowed, **k); FULL.append((r["Q_sim"].copy(), r["logP"].copy(), r["logI"].copy())); return r


if __name__ == "__main__":
    t0 = time.time(); PhysicsPrior.run = run
    T = build_table(); pp = PhysicsPrior(T)
    for sc, (how, folds) in rr.schemes(T).items():
        FULL.clear()
        P, Pmlp, prior, _ = rr.run_scheme(T, pp, how, folds, with_ablation=(sc == "block5"))
        np.savez(D / f"{name}_{sc}.npz", **{f"{t}__{k}": v for t in P for k, v in P[t].items()},
                 **{f"{t}__mlp_seeds": v for t, v in Pmlp.items()}, prior_log10_Qalign=prior,
                 Q_sim_by_fold=np.array([f[0] for f in FULL]), logP_by_fold=np.array([f[1] for f in FULL]), logI_by_fold=np.array([f[2] for f in FULL]))
        print(name, sc, f"{time.time() - t0:.0f} s", flush=True)
    json.dump(dict(run=name, macos=platform.mac_ver()[0], finished=time.strftime("%Y-%m-%d %H:%M:%S"),
                   separate_numba_cache=bool(os.environ.get("NUMBA_CACHE_DIR")),
                   env={k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}),
              open(D / f"{name}_info.json", "w"), indent=1)
