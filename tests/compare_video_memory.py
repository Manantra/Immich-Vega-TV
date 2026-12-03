# SPDX-License-Identifier: GPL-3.0-only
"""Compare completed local VVD memory runs; not a leak detector."""
import argparse
import json
import math
from pathlib import Path
from vvd_memory_monitor import FIELDS

def comparison(phases, mode):
    if mode not in ("navigation", "paused", "play"):
        raise ValueError("Invalid memory control mode")
    expected = ["baseline"]
    for cycle in range(1, 13):
        if mode != "navigation" and cycle in (1, 6, 12):
            expected.append(f"{'playing' if mode == 'play' else 'paused'}-{cycle}")
        expected.append(f"closed-{cycle}")
    expected.append("final-idle")
    if [p["phase"] for p in phases] != expected:
        raise ValueError("Incomplete or unexpected measurement phases")
    if len({p["pid"] for p in phases}) != 1:
        raise ValueError("Process changed within run")
    for p in phases:
        if not isinstance(p["samples"], int) or p["samples"] < 3:
            raise ValueError("Insufficient samples")
        for field in FIELDS:
            value = p[field]
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError("Invalid memory value")
    by_name = {p["phase"]: p for p in phases}
    baseline, first, final = (by_name[name] for name in ("baseline", "closed-1", "final-idle"))
    return {
        "mode": mode,
        "pid": baseline["pid"],
        "phase_samples": sum(p["samples"] for p in phases),
        "metrics": {field: {
            "baseline": baseline[field],
            "first_closed": first[field],
            "final_idle": final[field],
            "delta_baseline": final[field] - baseline[field],
            "delta_first_close": final[field] - first[field],
        } for field in FIELDS},
        "closed_pss": [by_name[f"closed-{i}"]["TOTAL_Pss"] for i in range(1, 13)],
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for mode in ("navigation", "paused", "play"):
        parser.add_argument(mode, type=Path)
    args = parser.parse_args()
    reports = []
    for mode in ("navigation", "paused", "play"):
        path = getattr(args, mode)
        reports.append(comparison(json.loads(path.read_text()), mode))
    if len({r["pid"] for r in reports}) != len(reports):
        raise ValueError("Expected distinct fresh processes")
    print(json.dumps(reports, indent=2))

if __name__ == "__main__":
    main()
