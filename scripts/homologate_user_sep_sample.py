from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STAGE = ROOT / "data" / "staging_reload_2026_08_09"
os.environ.update(
    MPFM_HOST="127.0.0.1",
    MPFM_PORT="8877",
    MPFM_AUTH_ENABLED="false",
    MPFM_DATA_DIR=str(STAGE),
    MPFM_DB_PATH=str(STAGE / "mpfm_local.db"),
    MPFM_DAILY_BACKUP="false",
    MPFM_STARTUP_BACKUP="false",
)

import server
from services.importing.sep_folder_scan_service import scan_sep_folder


def main() -> None:
    source_root = Path(r"C:\Users\mauri\OneDrive\Desktop\24")
    _candidates, selected, preview = scan_sep_folder(
        source_root,
        date_from="2026-09-01",
        date_to="2026-09-04",
        include_incomplete_days=False,
    )
    if preview["stats"]["selected_count"] != 12 or any(not day.get("is_complete") for day in preview["days"]):
        raise RuntimeError(f"Preview SEP não atende carga completa: {preview['stats']}")
    result = server.process_file_list(
        [(item.path, item.name) for item in selected],
        server.DEFAULT_DENSITY,
        source_type="manual-sep-folder",
        source_ref=str(source_root),
        force_overwrite=True,
    )

    db = sqlite3.connect(STAGE / "mpfm_local.db")
    db.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in db.execute(
            """SELECT day_ref, COUNT(*) AS row_count, COUNT(DISTINCT tag) AS tag_count,
                      COUNT(DISTINCT source_record_id) AS source_count
               FROM measurements_curated
               WHERE bank='SEP' AND day_ref BETWEEN '2026-09-01' AND '2026-09-04'
               GROUP BY day_ref ORDER BY day_ref"""
        )]
        source_files = [dict(row) for row in db.execute(
            """SELECT production_date, fluid_kind, COUNT(*) AS file_count
               FROM sep_source_files
               WHERE production_date BETWEEN '2026-09-01' AND '2026-09-04'
               GROUP BY production_date, fluid_kind ORDER BY production_date, fluid_kind"""
        )]
        issue_count = db.execute(
            "SELECT COUNT(*) FROM validation_issues WHERE day_ref BETWEEN '2026-09-01' AND '2026-09-04' AND run_id=?",
            (result.get("run_id"),),
        ).fetchone()[0]
        health = db.execute("PRAGMA quick_check").fetchone()[0]
    finally:
        db.close()

    report = {
        "stage_db": str(STAGE / "mpfm_local.db"),
        "preview_stats": preview["stats"],
        "preview_days": [{"date": d["date"], "phases": d["phase_labels"], "files": len(d["items"])} for d in preview["days"]],
        "import": {"ok": result.get("ok"), "status": result.get("status"), "run_id": result.get("run_id"), "last_date": result.get("last_date"), "import_check": result.get("import_check"), "log": result.get("log", [])},
        "curated_sep_days": rows,
        "sep_source_files": source_files,
        "run_issue_count": issue_count,
        "quick_check": health,
    }
    out = ROOT / "docs" / "auditoria_20260914" / "user_folder_sep_homologation.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
