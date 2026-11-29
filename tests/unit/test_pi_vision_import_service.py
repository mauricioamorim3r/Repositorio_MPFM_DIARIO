from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from openpyxl import Workbook

from services.importing.pi_vision_import_service import import_pi_excel


HEADERS = [
    "DataHora",
    "Medidor",
    "Variavel",
    "Canal",
    "Grupo",
    "Valor",
    "PI Dia Coleta",
    "PI Inicio",
    "PI Final",
    "PI Modo",
    "PI Status Coleta",
    "Qualidade",
]


def _create_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE pi_vision_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            tag TEXT NOT NULL,
            variable_name TEXT NOT NULL DEFAULT '',
            channel TEXT NOT NULL DEFAULT '',
            group_name TEXT NOT NULL DEFAULT '',
            timestamp TEXT NOT NULL,
            day_ref TEXT NOT NULL DEFAULT '',
            value REAL,
            quality TEXT DEFAULT 'Good',
            source TEXT DEFAULT 'pi_vision',
            source_file TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX idx_pi_vision_readings_uq
        ON pi_vision_readings(tag, variable_name, channel, timestamp)
        """
    )
    return conn


def _write_workbook(path: Path, rows: list[dict], headers: list[str] = HEADERS) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "PI_EXTRACT_TOTAL"
    sheet.append(headers)
    for row in rows:
        sheet.append([row.get(header) for header in headers])
    workbook.save(path)


def _daily_row(variable: str, value, **overrides) -> dict:
    row = {
        "DataHora": "2026-10-08T13:00:00-03:00",
        "Medidor": "PE_2",
        "Variavel": variable,
        "Canal": "Used",
        "Grupo": "Envelope",
        "Valor": value,
        "PI Dia Coleta": "2026-10-07",
        "PI Inicio": "07/10/2026 00:00:00",
        "PI Final": "07/10/2026 23:59:59",
        "PI Modo": "DAILY_CONTROL_V5",
        "PI Status Coleta": "OK",
        "Qualidade": "GOOD",
    }
    row.update(overrides)
    return row


def test_daily_control_import_uses_operational_day_and_upserts_corrections(tmp_path: Path):
    workbook = tmp_path / "pi_extract.xlsx"
    rows = [
        _daily_row("WLR", 12.5),
        _daily_row("Meter Status 1", "Normal", Grupo="Status", Canal=""),
        _daily_row("Pressure", 52.3, Qualidade="BAD"),
    ]
    _write_workbook(workbook, rows)
    conn = _create_db()

    first = import_pi_excel(conn, workbook)
    assert first["inserted"] == 3
    assert first["updated"] == 0

    rows[0]["DataHora"] = "2026-10-09T08:00:00-03:00"
    rows[1]["DataHora"] = "2026-10-09T08:00:00-03:00"
    rows[2]["DataHora"] = "2026-10-09T08:00:00-03:00"
    _write_workbook(workbook, rows)
    second = import_pi_excel(conn, workbook)

    assert second["inserted"] == 0
    assert second["updated"] == 0
    assert second["unchanged"] == 3
    assert conn.execute("SELECT COUNT(*) FROM pi_vision_readings").fetchone()[0] == 3

    rows[0]["Valor"] = 13.0
    rows[2]["Qualidade"] = "GOOD"
    _write_workbook(workbook, rows)
    third = import_pi_excel(conn, workbook)
    assert third["updated"] == 2

    result = {
        (row[0], row[1]): row[2:]
        for row in conn.execute(
            """
            SELECT variable_name, timestamp, day_ref, value, value_text, quality
            FROM pi_vision_readings
            """
        )
    }
    assert result[("WLR", "2026-10-07T00:00:00")] == (
        "2026-10-07",
        13.0,
        None,
        "Good",
    )
    assert result[("Meter Status 1", "2026-10-07T00:00:00")] == (
        "2026-10-07",
        None,
        "Normal",
        "Good",
    )
    assert result[("Pressure", "2026-10-07T00:00:00")][-1] == "Good"
    conn.close()


def test_legacy_import_falls_back_to_datahora_and_flags_bad_quality(tmp_path: Path):
    workbook = tmp_path / "legacy.xlsx"
    _write_workbook(
        workbook,
        [
            {
                "DataHora": "07/10/2026 12:30:00",
                "Medidor": "PE_4",
                "Variavel": "Pressure",
                "Canal": "",
                "Grupo": "Envelope",
                "Valor": 48.2,
                "Qualidade": "BAD",
            }
        ],
        headers=["DataHora", "Medidor", "Variavel", "Canal", "Grupo", "Valor", "Qualidade"],
    )
    conn = _create_db()

    result = import_pi_excel(conn, workbook)

    assert result["inserted"] == 1
    assert conn.execute(
        "SELECT timestamp, day_ref, quality FROM pi_vision_readings"
    ).fetchone() == ("2026-10-07T12:30:00", "2026-10-07", "Bad")
    conn.close()


def test_import_rejects_missing_extract_sheet_and_required_headers(tmp_path: Path):
    workbook = Workbook()
    workbook.active.append(["DataHora", "Medidor", "Variavel", "Valor"])
    no_sheet = tmp_path / "no_sheet.xlsx"
    workbook.save(no_sheet)

    conn = _create_db()
    with pytest.raises(ValueError, match="Aba 'PI_EXTRACT_TOTAL' não encontrada"):
        import_pi_excel(conn, no_sheet)

    wrong_headers = tmp_path / "wrong_headers.xlsx"
    _write_workbook(
        wrong_headers,
        [],
        headers=["DataHora", "Medidor", "Variavel"],
    )
    with pytest.raises(ValueError, match="colunas obrigatórias"):
        import_pi_excel(conn, wrong_headers)
    conn.close()


def test_schema_migration_adds_text_value_column():
    from db_schema import apply_schema, run_migrations

    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    apply_schema(cursor)
    cursor.execute("ALTER TABLE pi_vision_readings DROP COLUMN value_text")

    run_migrations(cursor)

    columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(pi_vision_readings)")
    }
    assert "value_text" in columns
    conn.close()


def test_schema_migration_recreates_empty_legacy_pi_table():
    from db_schema import apply_schema, run_migrations

    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    apply_schema(cursor)
    cursor.execute("DROP TABLE pi_vision_readings")
    cursor.execute(
        """
        CREATE TABLE pi_vision_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tag TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            value REAL
        )
        """
    )

    run_migrations(cursor)

    columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(pi_vision_readings)")
    }
    assert {"variable_name", "channel", "group_name", "day_ref", "value_text"} <= columns
    conn.close()
