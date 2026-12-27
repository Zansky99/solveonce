#!/usr/bin/env python3
"""Headless demo: resolve the seed queue and print measured token economics.
Usage: python3 scripts/demo.py   (add DL_API_KEY / MEKO_API_KEY env for live)"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solveonce.agents import SolveOnce
from solveonce.meko import get_backend


def main():
    backend = get_backend(os.path.join(tempfile.mkdtemp(), "demo.db")) \
        if not os.environ.get("MEKO_API_KEY") else get_backend()
    eng = SolveOnce(backend)
    eng.seed(force=True)
    print(f"Backend: {backend.label}\n")
    for tid in ("TCK-1042", "TCK-1043", "TCK-1044", "TCK-1045", "TCK-1046"):
        t = eng.resolve(tid)
        m = t["metrics"]
        print(f"{tid} [{t['category']}/{t['priority']}] "
              f"{'★ FROM MEMORY' if t['solved_from_memory'] else 'solved + promoted'} "
              f"QA {t['qa']['score']}/100 · slice {m['slice_tokens']:,} vs "
              f"baseline {m['baseline_tokens']:,} tok ({m['saved_pct']}% saved)")
    s = eng.summary()
    print(f"\nResolved {s['resolved']}/{s['tickets_total']} · from memory "
          f"{s['solved_from_memory']} (reuse {s['reuse_rate_pct']}%) · "
          f"tokens saved {s['tokens']['saved_tokens']:,} ({s['tokens']['saved_pct']}%, "
          f"{s['tokens']['ratio']}x compression)")


if __name__ == "__main__":
    main()
