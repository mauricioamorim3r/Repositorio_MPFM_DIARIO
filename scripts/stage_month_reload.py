#!/usr/bin/env python3
"""Create an isolated, empty-for-selected-months reimport workspace.

The live SQLite source is opened read-only and never changed. The staged copy
keeps audit/import metadata while removing only measurement facts and marking
the corresponding imported files eligible for reprocessing.
"""
from __future__ import annotations

import argparse
import calendar
import json
import re
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from db_schema import apply_schema, rebuild_active_view, run_migrations


def month_bounds(month: str) -> tuple[str, str]:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError(f"mês inválido: {month}; use YYYY-MM")
    year, mon = map(int, month.split("-"))
    next_year, next_month = (year + 1, 1) if mon == 12 else (year, mon + 1)
    return f"{month}-01", f"{next_year:04d}-{next_month:02d}-01"


def count_month(conn: sqlite3.Connection, month: str) -> dict:
    start, end = month_bounds(month)
    return {
        "measurements_curated": conn.execute(
            "SELECT COUNT(*) FROM measurements_curated WHERE day_ref>=? AND day_ref<?", (start, end)
        ).fetchone()[0],
        "measurements_raw": conn.execute(
            "SELECT COUNT(*) FROM measurements_raw WHERE content_date>=? AND content_date<?", (start, end)
        ).fetchone()[0],
        "files_imported": conn.execute(
            "SELECT COUNT(*) FROM files_imported WHERE content_date>=? AND content_date<?", (start, end)
        ).fetchone()[0],
        "validation_issues": conn.execute(
            "SELECT COUNT(*) FROM validation_issues WHERE day_ref>=? AND day_ref<?", (start, end)
        ).fetchone()[0],
        "sep_sources_preserved": conn.execute(
            "SELECT COUNT(*) FROM sep_source_files WHERE production_date>=? AND production_date<?", (start, end)
        ).fetchone()[0],
    }


def rules_from_cadastro(path: Path) -> tuple[list[str], list[dict]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    inactive, rules = [], []
    for section in ("banks_subsea", "banks_topside"):
        for entry in data.get(section, []):
            tag = str(entry.get("sistema") or "").strip().replace(" ", "_")
            if not tag:
                continue
            active = entry.get("ativo", True) is not False
            if not active:
                inactive.append(tag)
            rules.append({
                "tag": tag,
                "active": active,
                "valid_from": str(entry.get("valid_from") or "").strip(),
                "valid_to": str(entry.get("valid_to") or "").strip(),
            })
    return inactive, rules


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-db", required=True, type=Path)
    parser.add_argument("--cadastro", type=Path, default=None)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--months", required=True, nargs="+", help="Meses a preparar, ex.: 2026-08 2026-09")
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    months = sorted(set(args.months))
    for month in months:
        month_bounds(month)
    source = args.source_db.resolve()
    data_dir = args.data_dir.resolve()
    staged_db = data_dir / source.name
    cadastro = (args.cadastro or source.parent / "cadastro.json").resolve()
    report_path = args.report.resolve()
    if not source.is_file() or source == staged_db:
        parser.error("banco de origem inexistente ou igual ao destino")
    if not cadastro.is_file():
        parser.error(f"cadastro não encontrado: {cadastro}")
    if staged_db.exists():
        parser.error(f"o banco de staging já existe: {staged_db}")

    data_dir.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True, timeout=120)
    dst = sqlite3.connect(staged_db, timeout=120)
    src.row_factory = sqlite3.Row
    dst.row_factory = sqlite3.Row
    src.execute("PRAGMA query_only=ON")
    try:
        src.backup(dst)
        apply_schema(dst.cursor())
        run_migrations(dst.cursor())
        dst.commit()
        before = {month: count_month(dst, month) for month in months}
        dst.execute("PRAGMA foreign_keys=ON")
        for month in months:
            start, end = month_bounds(month)
            dst.execute("DELETE FROM measurements_curated WHERE day_ref>=? AND day_ref<?", (start, end))
            dst.execute("DELETE FROM measurements_raw WHERE content_date>=? AND content_date<?", (start, end))
            dst.execute("DELETE FROM validation_issues WHERE day_ref>=? AND day_ref<?", (start, end))
            dst.execute(
                "UPDATE files_imported SET processed_ok=0, publication_status='failed', "
                "message='Reimportação preparada em cópia de staging' WHERE content_date>=? AND content_date<?",
                (start, end),
            )
        dst.execute("DELETE FROM measurement_dimensions")
        inactive, rules = rules_from_cadastro(cadastro)
        rebuild_active_view(dst, inactive, rules)
        dst.execute("PRAGMA foreign_key_check").fetchall()
        dst.commit()
        after = {month: count_month(dst, month) for month in months}
        quick_check = dst.execute("PRAGMA quick_check").fetchone()[0]
        fk_violations = dst.execute("PRAGMA foreign_key_check").fetchall()
    except Exception:
        dst.close()
        src.close()
        staged_db.unlink(missing_ok=True)
        raise
    dst.close()
    src.close()
    shutil.copy2(cadastro, data_dir / "cadastro.json")

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_db": str(source),
        "source_unchanged": True,
        "staging_data_dir": str(data_dir),
        "staging_db": str(staged_db),
        "months_prepared": months,
        "before": before,
        "after": after,
        "quick_check": quick_check,
        "foreign_key_violations_after": len(fk_violations),
        "preserved": ["processing_runs", "source_files_raw", "parsing_events_raw", "sep_source_files", "sep_alignments", "daily_cards", "recon_runs", "recon_campaigns", "all months outside the selected range"],
        "reimport_behavior": "files_imported rows remain as audit history but are marked failed so identical files can be retried",
        "promotion": "not performed; validate with source PDFs/TXTs and compare outputs first",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if quick_check == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
