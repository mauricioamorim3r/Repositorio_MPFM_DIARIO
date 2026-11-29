import sqlite3
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook

from services.painel_operador.staging_service import PainelOperadorStagingService


def _create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE painel_operador_anp_export_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            finished_at TEXT NOT NULL,
            module_root TEXT NOT NULL,
            status TEXT DEFAULT 'ok',
            total_files INTEGER DEFAULT 0,
            total_rows INTEGER DEFAULT 0,
            counts_json TEXT DEFAULT '{}',
            notes TEXT DEFAULT ''
        );
        CREATE TABLE painel_operador_anp_export_rows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            import_run_id INTEGER NOT NULL,
            stable_key TEXT NOT NULL UNIQUE,
            source_file TEXT NOT NULL,
            source_path TEXT NOT NULL,
            sheet_name TEXT DEFAULT '',
            row_number INTEGER DEFAULT 0,
            family TEXT DEFAULT '',
            export_name TEXT DEFAULT '',
            record_kind TEXT DEFAULT '',
            installation TEXT DEFAULT '',
            installation_code TEXT DEFAULT '',
            tag TEXT DEFAULT '',
            element_tag TEXT DEFAULT '',
            serial_number TEXT DEFAULT '',
            reference_date TEXT DEFAULT '',
            period_start TEXT DEFAULT '',
            period_end TEXT DEFAULT '',
            event_at TEXT DEFAULT '',
            detected_at TEXT DEFAULT '',
            returned_at TEXT DEFAULT '',
            collection_at TEXT DEFAULT '',
            file_loaded_at TEXT DEFAULT '',
            volume_corrigido REAL,
            volume_bruto REAL,
            volume_liquido REAL,
            bsw_percent REAL,
            bsw_max_percent REAL,
            pressure_kpa REAL,
            temperature_c REAL,
            failure_code TEXT DEFAULT '',
            notification_type TEXT DEFAULT '',
            failure_type TEXT DEFAULT '',
            received_file TEXT DEFAULT '',
            payload_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL
        );
        """
    )


def _write_malformed_dimension_workbook(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Export"
    sheet.append(("C�digo da Falha", "Data & Hora Falha", "BSW (%)", "BSW M�ximo (%)"))
    sheet.append(("BACALHAU 2026.001", "2026-10-07", 0.01, 0.04))
    sheet.append(("Filtros aplicados:\nInstala��o � FPSO BACALHAU", None, None, None))
    workbook.save(path)

    rewritten = path.with_suffix(".rewritten.xlsx")
    with ZipFile(path, "r") as source, ZipFile(rewritten, "w", ZIP_DEFLATED) as target:
        for item in source.infolist():
            content = source.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                text = content.decode("utf-8")
                start = text.index("<dimension ")
                end = text.index("/>", start) + 2
                content = (text[:start] + '<dimension ref="A1:A1"/>' + text[end:]).encode("utf-8")
            target.writestr(item, content)
    rewritten.replace(path)


def test_import_anp_exports_reads_malformed_dimensions_and_skips_filter_rows(tmp_path: Path) -> None:
    workbook_path = tmp_path / "BSW.xlsx"
    database_path = tmp_path / "panel.db"
    _write_malformed_dimension_workbook(workbook_path)

    connection = sqlite3.connect(database_path)
    _create_schema(connection)
    connection.close()

    def connect() -> sqlite3.Connection:
        db = sqlite3.connect(database_path)
        db.row_factory = sqlite3.Row
        return db

    result = PainelOperadorStagingService(tmp_path).import_anp_exports(connect)

    assert result["counts"]["BSW.xlsx"]["rows"] == 1
    assert result["total_rows"] == 1
    with connect() as db:
        row = db.execute(
            """
            SELECT failure_code, reference_date, bsw_percent, bsw_max_percent
            FROM painel_operador_anp_export_rows
            """
        ).fetchone()
    assert dict(row) == {
        "failure_code": "BACALHAU 2026.001",
        "reference_date": "2026-10-07",
        "bsw_percent": 0.01,
        "bsw_max_percent": 0.04,
    }
