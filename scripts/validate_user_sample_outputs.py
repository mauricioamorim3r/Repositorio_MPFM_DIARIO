from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "staging_reload_2026_08_09" / "mpfm_local.db"
WORKBOOK = ROOT / "data" / "staging_reload_2026_08_09" / "outputs" / "MPFM_MAR_2026.xlsx"
DAY = "2026-03-01"
RUN_ID = 981


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        curated = [dict(row) for row in conn.execute(
            """SELECT bank,row_kind,COUNT(*) AS row_count,COUNT(DISTINCT tag) AS tag_count,
                      COUNT(DISTINCT hour_ref) AS hour_count
               FROM measurements_active WHERE day_ref=? AND bank IN ('B10','SEP')
               GROUP BY bank,row_kind ORDER BY bank,row_kind""", (DAY,)
        )]
        recon_metrics = [dict(row) for row in conn.execute(
            """SELECT tag,metric_name,metric_value,metric_unit FROM measurements_active
               WHERE day_ref=? AND bank='B10' AND row_kind='recon' ORDER BY tag,metric_name""", (DAY,)
        )]
        cards = [dict(row) for row in conn.execute(
            "SELECT bank,card_type,tag,is_official,resolution_status FROM daily_cards WHERE production_date=? AND bank=? ORDER BY card_type,tag",
            (DAY, "B10"),
        )]
        recon_table = [dict(row) for row in conn.execute(
            "SELECT issue_type,severity,COUNT(*) AS n FROM validation_issues WHERE run_id=? GROUP BY issue_type,severity ORDER BY issue_type",
            (RUN_ID,),
        )]
    finally:
        conn.close()

    workbook_rows = {}
    if WORKBOOK.exists():
        wb = load_workbook(WORKBOOK, read_only=True, data_only=True)
        for sheet_name in ("DAILYS", "HOURLYS", "RECON"):
            ws = wb[sheet_name]
            rows = ws.iter_rows(values_only=True)
            headers = None
            matched = []
            for row in rows:
                values = list(row)
                if headers is None and "ProductionDate" in values and "Bank" in values:
                    headers = values
                    continue
                if headers is None:
                    continue
                index = {str(value): i for i, value in enumerate(headers) if value is not None}
                bank_i = index.get("Bank")
                day_i = index.get("ProductionDate")
                if bank_i is None or day_i is None or len(values) <= max(bank_i, day_i):
                    continue
                if values[bank_i] == "B10" and str(values[day_i])[:10] == DAY:
                    fields = ("Granularity", "Hour", "Tag", "MPFM corr HC (t)", "SEP HC (t)", "Recon Daily HC (t)", "Recon Soma h. HC (t)", "Recon Δ HC (t)")
                    matched.append({key: values[index[key]] for key in fields if key in index and index[key] < len(values)})
            workbook_rows[sheet_name] = {"matched_row_count": len(matched), "sample_rows": matched[:3]}
        wb.close()

    report = {
        "day": DAY,
        "stage_only": True,
        "workbook_path": str(WORKBOOK),
        "workbook_exists": WORKBOOK.exists(),
        "active_db_rows": curated,
        "reconciliation_metrics_in_db": recon_metrics,
        "cards_for_bank_day": cards,
        "workbook_rows": workbook_rows,
        "run_issues": recon_table,
        "quick_check": "validated during import run report",
    }
    out = ROOT / "docs" / "auditoria_20260914" / "user_folder_output_consistency.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
