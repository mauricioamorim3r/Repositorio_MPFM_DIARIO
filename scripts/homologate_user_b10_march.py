from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STAGE = ROOT / "data" / "staging_reload_2026_08_09"
SOURCE = Path(r"C:\Users\mauri\OneDrive\Desktop\24")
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
    pdf_pattern = re.compile(r"B10_MPFM_(Daily|Hourly)-(\d{8})-(\d{6})", re.I)
    pdfs = []
    for path in SOURCE.rglob("B10_MPFM_*.pdf"):
        match = pdf_pattern.search(path.name)
        if not match:
            continue
        kind, date_part, time_part = match.groups()
        stamp = datetime.strptime(date_part + time_part, "%Y%m%d%H%M%S")
        production_day = (stamp.date() - timedelta(days=1)) if kind.lower() == "daily" else (stamp - timedelta(hours=1)).date()
        if production_day.isoformat() == "2026-03-01":
            pdfs.append(path)
    _candidates, sep_files, sep_preview = scan_sep_folder(
        SOURCE,
        date_from="2026-03-01",
        date_to="2026-03-01",
        folder_names=["SEP_TESTE_CV"],
        include_incomplete_days=False,
    )
    if len(pdfs) != 25 or len(sep_files) < 3 or not sep_preview["days"][0]["is_complete"]:
        raise RuntimeError(f"Amostra diária incompleta: pdfs={len(pdfs)}, sep={len(sep_files)}, stats={sep_preview['stats']}")
    before = {p: p.stat().st_mtime_ns for p in (STAGE / "outputs").glob("MPFM_SET_2026.xlsx")}
    result = server.process_file_list(
        [(path, path.name) for path in pdfs] + [(item.path, item.name) for item in sep_files],
        server.DEFAULT_DENSITY,
        source_type="manual-operational-sample",
        source_ref=str(SOURCE),
        force_overwrite=True,
    )

    db_path = STAGE / "mpfm_local.db"
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    try:
        run_id = result.get("run_id")
        current_rows = [dict(row) for row in db.execute(
            """SELECT bank,row_kind,COUNT(*) AS row_count,COUNT(DISTINCT tag) AS tag_count,
                      COUNT(DISTINCT hour_ref) AS hour_count
               FROM measurements_curated WHERE run_id=? AND day_ref=?
               GROUP BY bank,row_kind ORDER BY bank,row_kind""",
            (run_id, "2026-03-01"),
        )]
        all_rows = [dict(row) for row in db.execute(
            """SELECT bank,row_kind,COUNT(*) AS row_count,COUNT(DISTINCT tag) AS tag_count,
                      COUNT(DISTINCT hour_ref) AS hour_count
               FROM measurements_curated WHERE day_ref=? GROUP BY bank,row_kind ORDER BY bank,row_kind""",
            ("2026-03-01",),
        )]
        issues = [dict(row) for row in db.execute(
            "SELECT issue_type,severity,COUNT(*) AS n FROM validation_issues WHERE run_id=? GROUP BY issue_type,severity ORDER BY severity,issue_type",
            (run_id,),
        )]
        recon = [dict(row) for row in db.execute(
            "SELECT bank,tag,status_final,horas_validas,cobertura_pct FROM recon_runs WHERE day_ref=? AND bank=? ORDER BY id DESC LIMIT 20",
            ("2026-03-01", "B10"),
        )]
        files = [dict(row) for row in db.execute(
            "SELECT ext,file_type,unit_code,processed_ok,COUNT(*) AS n FROM files_imported WHERE run_id=? GROUP BY ext,file_type,unit_code,processed_ok ORDER BY ext,file_type,unit_code",
            (run_id,),
        )]
        health = db.execute("PRAGMA quick_check").fetchone()[0]
    finally:
        db.close()
    report = {
        "stage_db": str(db_path),
        "production_db_touched": False,
        "source_day": "2026-03-01",
        "pdf_file_count": len(pdfs),
        "sep_preview": {"stats": sep_preview["stats"], "phases": sep_preview["days"][0]["phase_labels"], "candidate_names": [item.name for item in sep_files]},
        "import": {"run_id": result.get("run_id"), "status": result.get("status"), "import_check": result.get("import_check"), "log": result.get("log", [])},
        "current_run_rows": current_rows,
        "day_rows_after_import": all_rows,
        "run_issues": issues,
        "reconciliation": recon,
        "file_status": files,
        "quick_check": health,
    }
    out = ROOT / "docs" / "auditoria_20260914" / "user_folder_b10_march_homologation.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "log"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
