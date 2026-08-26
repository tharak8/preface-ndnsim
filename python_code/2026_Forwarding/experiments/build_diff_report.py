"""Comprehensive before/after diff report: every CSV present in BOTH
results_learning/ (pre-Change-1) and results_learning_v2/ (post-Change-1/2/3/4),
diffed on EVERY Y_<series> column (not just Y_proposed -- the previous diff
report's own gap: it only checked the proposed column and consequently missed
a large shift in the FRESH baseline).

For each matched (file, row, column), reports old value, new value, absolute
and relative diff, and flags rows where the diff exceeds 3x the NEW run's own
SEM for that series (when a matching Y_<series>_error column exists) as a
statistically-significant shift, not just numerical noise from the different
seeds used across the two runs.

Two distinct causes of "the numbers changed" are separated explicitly:
  - Change 1 (physics): every SAT/HR/RToF/energy-type number can move.
  - Change 4 (error semantics): Y_*_error changed meaning from CI95-halfwidth
    to SEM -- a column that "changed" only because of this is flagged
    separately (ERROR_SEMANTICS) rather than folded into the physics diff,
    since conflating the two would misattribute a bookkeeping change as a
    simulation result.
"""
from __future__ import annotations

import csv

from .common import OUTPUT_ROOT, PRE_AUDIT_ROOT

FLAG_SIGMA = 3.0


def read_csv_rows(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def main():
    old_dir = PRE_AUDIT_ROOT / "forwarding"
    new_dir = OUTPUT_ROOT / "forwarding"
    if not old_dir.exists():
        print(f"no pre-audit directory at {old_dir} -- nothing to diff against")
        return

    old_files = {p.name for p in old_dir.glob("*.csv")}
    new_files = {p.name for p in new_dir.glob("*.csv")}
    shared = sorted(old_files & new_files)
    new_only = sorted(new_files - old_files)
    old_only = sorted(old_files - new_files)

    report_lines = []
    summary = []  # (filename, column, n_rows, mean_abs_diff, max_abs_diff, n_flagged)

    report_lines.append("Full before/after diff report: results_learning/ (pre-Change-1) vs. results_learning_v2/ (post-Change-1/2/3/4)")
    report_lines.append(f"FLAG = |new - old| > {FLAG_SIGMA}x the new run's own SEM for that series (when available).")
    report_lines.append("ERROR_SEMANTICS = a Y_*_error column whose value changed only because Change 4 redefined")
    report_lines.append("  Y_*_error from a 95% CI half-width to a SEM -- not a physics-driven change.")
    report_lines.append("")
    report_lines.append(f"Files only in the new tree (no pre-audit baseline to diff): {new_only}")
    report_lines.append(f"Files only in the old tree (not regenerated this pass): {old_only}")
    report_lines.append("")

    for fname in shared:
        old_rows = read_csv_rows(old_dir / fname)
        new_rows = read_csv_rows(new_dir / fname)
        if not old_rows or not new_rows:
            continue
        x_col_old = old_rows[0].keys().__iter__().__next__()
        x_col_new = new_rows[0].keys().__iter__().__next__()
        if x_col_old != x_col_new:
            report_lines.append(f"{fname}: X column name differs ({x_col_old} vs {x_col_new}), skipped")
            continue
        x_col = x_col_old

        old_by_x = {r[x_col]: r for r in old_rows}

        old_cols = set(old_rows[0].keys())
        new_cols = set(new_rows[0].keys())

        # policy-series columns: Y_<name> present in both files, excluding error/ci95/std suffixes
        series_cols = sorted(
            c for c in (old_cols & new_cols)
            if c.startswith("Y_") and not c.endswith(("_error", "_ci95", "_std"))
        )
        error_cols = sorted(
            c for c in (old_cols & new_cols)
            if c.startswith("Y_") and c.endswith("_error")
        )

        report_lines.append(f"=== {fname} ===")
        for col in series_cols:
            err_col = col + "_error"
            diffs = []
            flagged = 0
            for new_row in new_rows:
                x = new_row[x_col]
                old_row = old_by_x.get(x)
                if old_row is None or col not in old_row:
                    continue
                try:
                    old_v, new_v = float(old_row[col]), float(new_row[col])
                except ValueError:
                    continue
                diff = new_v - old_v
                diffs.append(diff)
                se = None
                if err_col in new_row:
                    try:
                        se = float(new_row[err_col])
                    except ValueError:
                        se = None
                is_flagged = se is not None and se > 0 and abs(diff) > FLAG_SIGMA * se
                if is_flagged:
                    flagged += 1
                report_lines.append(
                    f"{fname} | {col} | {x_col}={x}: old={old_v:.4f} new={new_v:.4f} "
                    f"diff={diff:+.4f}{' [FLAG]' if is_flagged else ''}"
                )
            if diffs:
                mean_abs = sum(abs(d) for d in diffs) / len(diffs)
                max_abs = max(abs(d) for d in diffs)
                summary.append((fname, col, len(diffs), mean_abs, max_abs, flagged))

        for col in error_cols:
            # error semantics changed (Change 4) -- report separately, not as a physics diff
            n_rows = 0
            for new_row in new_rows:
                x = new_row[x_col]
                old_row = old_by_x.get(x)
                if old_row is None or col not in old_row:
                    continue
                n_rows += 1
            if n_rows:
                report_lines.append(f"{fname} | {col}: ERROR_SEMANTICS -- meaning changed from CI95 half-width to SEM (Change 4); not diffed as physics.")

        report_lines.append("")

    # summary sorted by largest mean absolute diff -- surfaces the biggest movers first,
    # so a reader doesn't have to scan the full per-row detail to find what changed most
    summary.sort(key=lambda t: -t[3])
    summary_lines = ["=== SUMMARY: largest mean |diff| per (file, column), across all shared files ==="]
    summary_lines.append(f"{'file':<55}{'column':<22}{'n':>4}{'mean|diff|':>12}{'max|diff|':>12}{'n_flagged':>11}")
    for fname, col, n, mean_abs, max_abs, flagged in summary:
        summary_lines.append(f"{fname:<55}{col:<22}{n:>4}{mean_abs:>12.4f}{max_abs:>12.4f}{flagged:>11}")

    out_path = OUTPUT_ROOT / "forwarding" / "full_diff_report.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        f.write("\n".join(summary_lines) + "\n\n\n" + "\n".join(report_lines) + "\n")

    print(f"wrote {out_path}")
    print("\n".join(summary_lines[:20]))
    total_flags = sum(s[5] for s in summary)
    print(f"\ntotal flagged (file,column,row) triples: {total_flags}")


if __name__ == "__main__":
    main()
