"""Record the software of the machine that ran the R2 scripts (output/r2_environment.json).

This describes one machine. Running it elsewhere writes that machine's record, which then differs from the shipped file.
The comparison uses the lock file of the revised analysis (September 2026).
"""
import importlib.metadata as im
import json
import platform
import sys

from rv_r2_metrics import OUT, ROOT

lock = next(p for p in (ROOT / "revision_2026-09" / "environment" / "requirements-lock.txt",
                        ROOT / "environment" / "revised_analysis_record" / "requirements-lock.txt") if p.exists())


def version(name):
    try:
        return im.version(name)
    except im.PackageNotFoundError:
        return None


want = dict(l.strip().split("==") for l in open(lock) if "==" in l and not l.startswith("#"))
have = {k: version(k) for k in want}
json.dump(dict(python=sys.version.split()[0], macos=platform.mac_ver()[0], machine=platform.machine(), packages_in_lock=len(want),
               differences_from_lock={k: [want[k], have[k]] for k in want if want[k] != have[k]}, packages=have),
          open(OUT / "r2_environment.json", "w"), indent=1)
