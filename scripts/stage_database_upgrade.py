#!/usr/bin/env python3
"""Create and validate a migrated SQLite snapshot without changing the live DB."""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

from db_schema import apply_schema, run_migrations


NATURAL_KEY = (
    "row_kind, day_ref, COALESCE(hour_ref,-1), bank, tag, instrument, metric_name"
)


def scalar(conn: sqlite3.Connection, sql: str) -> int:
    row = conn.execute(sql).fetchone()
    return int(row[0] or 0)


def assess(conn: sqlite3.Connection) -> dict:
    quick = conn.execute("PRAGMA quick_check").fetchone()[0]
    foreign_keys = conn.execute("PRAGMA foreign_key_check").fetchall()
    duplicate_groups = scalar(
        conn,
        f"""SELECT COUNT(*) FROM (
            SELECT {NATURAL_KEY}
            FROM measurements_curated
            WHERE is_official=1
            GROUP BY {NATURAL_KEY}
            HAVING COUNT(*) > 1
        )""",
    )
    duplicate_excess = scalar(
        conn,
        f"""SELECT COALESCE(SUM(n - 1), 0) FROM (
            SELECT COUNT(*) AS n
            FROM measurements_curated
            WHERE is_official=1
            GROUP BY {NATURAL_KEY}
            HAVING COUNT(*) > 1
        )""",
    )
    fk_by_table = Counter(str(row[0]) for row in foreign_keys)
    return {
        "quick_check": quick,
        "foreign_key_violations": len(foreign_keys),
        "foreign_key_violations_by_table": dict(sorted(fk_by_table.items())),
        "official_duplicate_groups": duplicate_groups,
        "official_duplicate_excess_rows": duplicate_excess,
        "counts": {
            "processing_runs": scalar(conn, "SELECT COUNT(*) FROM processing_runs"),
            "files_imported": scalar(conn, "SELECT COUNT(*) FROM files_imported"),
            "source_files_raw": scalar(conn, "SELECT COUNT(*) FROM source_files_raw"),
            "measurements_raw": scalar(conn, "SELECT COUNT(*) FROM measurements_raw"),
            "measurements_curated": scalar(conn, "SELECT COUNT(*) FROM measurements_curated"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Banco SQLite de origem")
    parser.add_argument("--staged-db", required=True, type=Path, help="Snapshot migrado de saída")
    parser.add_argument("--report", required=True, type=Path, help="Relatório JSON antes/depois")
    args = parser.parse_args()
    source = args.source.resolve()
    staged = args.staged_db.resolve()
    report_path = args.report.resolve()
    if not source.is_file():
        parser.error(f"banco de origem não encontrado: {source}")
    if source == staged:
        parser.error("o snapshot de saída deve ser diferente do banco de origem")

    staged.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    if staged.exists():
        parser.error(f"o snapshot de saída já existe: {staged}")

    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True, timeout=60)
    dst = sqlite3.connect(staged, timeout=60)
    try:
        before = assess(src)
        src.backup(dst)
        apply_schema(dst.cursor())
        run_migrations(dst.cursor())
        dst.commit()
        after = assess(dst)
    finally:
        src.close()
        dst.close()

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source": str(source),
        "staged_db": str(staged),
        "source_unchanged": True,
        "automatic_data_repair_performed": False,
        "before": before,
        "after": after,
        "decision": (
            "O snapshot recebeu apenas schema/migrações. Duplicatas e órfãos históricos "
            "foram inventariados e exigem evidência operacional antes de qualquer saneamento."
        ),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if after["quick_check"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
