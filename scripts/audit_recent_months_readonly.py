#!/usr/bin/env python3
"""Read-only inventory of monthly measurement rows and import outcomes."""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--start", required=True, help="Inclusive YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="Exclusive YYYY-MM-DD")
    parser.add_argument("--output", default="", help="Optional JSON report path")
    args = parser.parse_args()
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    file_columns = {row[1] for row in conn.execute("PRAGMA table_info(files_imported)")}
    publication_expr = "COALESCE(publication_status,'legacy')" if "publication_status" in file_columns else "'legacy'"
    curated_columns = {row[1] for row in conn.execute("PRAGMA table_info(measurements_curated)")}
    raw_link_expr = "SUM(source_file_raw_id IS NOT NULL)" if "source_file_raw_id" in curated_columns else "0"
    report = {
        "window": {"start_inclusive": args.start, "end_exclusive": args.end},
        "measurements_by_month_kind_bank": [dict(row) for row in conn.execute(
            f"""SELECT substr(day_ref,1,7) AS month, row_kind, bank,
                      COUNT(*) AS metric_rows, COUNT(DISTINCT day_ref) AS days,
                      COUNT(DISTINCT tag) AS tags,
                      SUM(run_id IS NULL) AS rows_without_run,
                      SUM(source_record_id IS NOT NULL) AS rows_with_sep_source,
                      {raw_link_expr} AS rows_with_raw_file,
                      MIN(day_ref) AS first_day, MAX(day_ref) AS last_day
               FROM measurements_curated
               WHERE day_ref>=? AND day_ref<?
               GROUP BY 1,2,3 ORDER BY 1,2,3""",
            (args.start, args.end),
        )],
        "imports_by_month_type_status": [dict(row) for row in conn.execute(
            f"""SELECT substr(content_date,1,7) AS month, file_type,
                      {publication_expr} AS publication_status,
                      processed_ok, COUNT(*) AS files
               FROM files_imported
               WHERE content_date>=? AND content_date<?
               GROUP BY 1,2,3,4 ORDER BY 1,2,3,4""",
            (args.start, args.end),
        )],
        "validation_issues_by_month": [dict(row) for row in conn.execute(
            """SELECT substr(day_ref,1,7) AS month, issue_type, COUNT(*) AS issues
               FROM validation_issues WHERE day_ref>=? AND day_ref<?
               GROUP BY 1,2 ORDER BY 1,2""",
            (args.start, args.end),
        )],
        "official_duplicate_groups_by_month": [dict(row) for row in conn.execute(
            """SELECT month, COUNT(*) AS duplicate_groups, SUM(rows_in_group-1) AS excess_rows
               FROM (
                 SELECT substr(day_ref,1,7) AS month, row_kind, day_ref,
                        COALESCE(hour_ref,-1) AS hour_ref, bank, tag, instrument, metric_name,
                        COUNT(*) AS rows_in_group
                 FROM measurements_curated
                 WHERE day_ref>=? AND day_ref<? AND is_official=1
                 GROUP BY 1,2,3,4,5,6,7,8 HAVING COUNT(*)>1
               ) GROUP BY month ORDER BY month""",
            (args.start, args.end),
        )],
    }
    conn.close()
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(serialized, encoding="utf-8")
    print(json.dumps({
        "window": report["window"],
        "monthly_measurement_groups": len(report["measurements_by_month_kind_bank"]),
        "imports": report["imports_by_month_type_status"],
        "issues": report["validation_issues_by_month"],
        "duplicates": report["official_duplicate_groups_by_month"],
        "report": str(Path(args.output).resolve()) if args.output else None,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
