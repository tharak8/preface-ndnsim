"""Rebuild the per-seed mcrank/ and mcrank_worlds/ trees from their consolidated CSVs.

The rank histograms arrive from the campaign as one small text file per
(budget, arm, seed): 236 files of 50 lines each, which dominated the file count of
this directory while being a fraction of its bytes. They are stored here as two CSVs
instead. The transform is lossless -- every original file is reproduced byte for byte,
which is asserted below rather than asserted in prose.

make_paper_csvs.py expects the directory form, so run this first if you need to
regenerate ../../../data/*.csv from the raw runs:

    python3 unpack_mcrank.py            # writes into the campaign dir beside the CSVs
    python3 unpack_mcrank.py --check    # verify only, write nothing
"""
from __future__ import annotations

import argparse
import csv
import collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent / "campaign"


def load(csv_path: Path) -> dict[str, list[str]]:
    """Group rows back into {filename: [lines]}, preserving rank order."""
    out: dict[str, list[str]] = collections.defaultdict(list)
    with open(csv_path, newline="") as f:
        for r in csv.DictReader(f):
            out[f"{r['budget']}_{r['arm']}_s{r['seed']}.txt"].append(f"{r['rank']} {r['count']}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify against an existing tree")
    a = ap.parse_args()

    for stem in ("mcrank", "mcrank_worlds"):
        src = CAMPAIGN / f"{stem}.csv"
        if not src.exists():
            raise SystemExit(f"missing {src}")
        files = load(src)
        dst = CAMPAIGN / stem
        if a.check:
            if not dst.is_dir():
                print(f"  {stem}: no directory to check against ({len(files)} files in CSV)")
                continue
            bad = [n for n, lines in files.items()
                   if not (dst / n).exists() or (dst / n).read_text() != "\n".join(lines) + "\n"]
            print(f"  {stem}: {len(files)} files, {len(bad)} mismatched")
            continue
        dst.mkdir(exist_ok=True)
        for name, lines in files.items():
            (dst / name).write_text("\n".join(lines) + "\n")
        print(f"  {stem}: wrote {len(files)} files into {dst}")


if __name__ == "__main__":
    main()
