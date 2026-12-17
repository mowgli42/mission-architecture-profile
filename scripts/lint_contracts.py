#!/usr/bin/env python3
"""Lint service contracts (contracts/README.md). Exits 1 if there are findings."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from map_contracts.lint import lint  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT), help="repo root; sources resolve from here")
    ap.add_argument("--contracts", default=None, help="contracts dir (default: <root>/contracts)")
    args = ap.parse_args()
    result = lint(args.root, args.contracts)
    for f in result.findings:
        print(f)
    print(f"{len(result.contracts)} contracts, {len(result.dictionary)} dictionary entries, {len(result.findings)} findings", file=sys.stderr)
    return 1 if result.findings else 0


if __name__ == "__main__":
    sys.exit(main())
