from __future__ import annotations

from pathlib import Path

import pandas as pd

from AUTOMACAO_HTML import gerar_base_unica_standalone as module
from AUTOMACAO_HTML.gerar_base_unica_standalone import (
    PI_DAILY_CONTROL_EXPECTED_METERS,
    _load_daily_control_v5_extract,
    run_pi_collection_for_days,
    update_master_pi_extract,
    validate_pi_collection_complete,
)


def test_daily_control_master_extract_replaces_same_day_record(tmp_path: Path):
    workbook = tmp_path / "pi_master.xlsx"
    original = pd.DataFrame([{
        "PI Modo": "DAILY_CONTROL_V5",
        "PI Dia Coleta": "2026-10-07",
        "PI Inicio": "07/10/2026 00:00:00",
        "PI Final": "07/10/2026 23:59:59",
        "DataHora": "2026-10-08T13:00:00-03:00",
        "Medidor": "PE_2",
        "Grupo": "Envelope",
        "Variavel": "WLR",
        "Canal": "Used",
        "Valor": 12.5,
    }])
    corrected = original.copy()
    corrected["DataHora"] = "2026-10-09T08:00:00-03:00"
    corrected["Valor"] = 13.0

    first = update_master_pi_extract(workbook, original)
    second = update_master_pi_extract(workbook, corrected)

    stored = pd.read_excel(workbook, sheet_name="PI_EXTRACT_TOTAL")
    assert first["total_rows"] == 1
    assert second["total_rows"] == 1
    assert len(stored) == 1
    assert stored.iloc[0]["Valor"] == 13.0
    assert stored.iloc[0]["DataHora"] == "2026-10-09T08:00:00-03:00"


def _complete_day(day: str) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "PI Dia Coleta": day,
            "PI Status Coleta": "OK",
            "Medidor": meter,
            "Variavel": "WLR",
            "Valor": index,
        }
        for index, meter in enumerate(sorted(PI_DAILY_CONTROL_EXPECTED_METERS), start=1)
    ])


def test_pi_collection_validation_lists_available_data():
    validation = validate_pi_collection_complete(
        _complete_day("2026-10-07"),
        ["2026-10-07"],
    )

    assert validation["complete"] is True
    assert validation["meters"] == sorted(PI_DAILY_CONTROL_EXPECTED_METERS)
    assert validation["variables"] == ["WLR"]
    assert validation["rows"] == 7


def test_pi_collection_validation_rejects_missing_meter():
    incomplete = _complete_day("2026-10-07")
    incomplete = incomplete[incomplete["Medidor"] != "PE_EO105"]

    validation = validate_pi_collection_complete(incomplete, ["2026-10-07"])

    assert validation["complete"] is False
    assert validation["missing_by_day"] == {"2026-10-07": ["PE_EO105"]}


def test_daily_control_loader_uses_only_requested_period(tmp_path: Path):
    history = tmp_path / "daily_control.xlsx"
    common = {
        "RunID": ["old", "target"],
        "ExtractionDateTime": ["2026-08-29T08:00:00-03:00", "2026-10-08T08:00:00-03:00"],
        "PeriodStart": ["28/08/2026 00:00:00", "07/10/2026 00:00:00"],
        "PeriodEnd": ["28/08/2026 23:59:59", "07/10/2026 23:59:59"],
        "Medidor": ["PE_2", "PE_4"],
        "Tag": ["18FT0506", "18FT1506"],
        "Tipo": ["SUBSEA", "SUBSEA"],
        "SourceFile": ["old.json", "target.json"],
    }
    with pd.ExcelWriter(history, engine="openpyxl") as writer:
        pd.DataFrame({**common, "WLR": [99.0, 12.5]}).to_excel(
            writer,
            sheet_name="Envelope",
            index=False,
        )
        pd.DataFrame({**common, "OverallStatus": ["GOOD", "GOOD"]}).to_excel(
            writer,
            sheet_name="Status",
            index=False,
        )

    result = _load_daily_control_v5_extract(
        history,
        pd.Timestamp("2026-10-07 00:00:00").to_pydatetime(),
        pd.Timestamp("2026-10-07 23:59:59").to_pydatetime(),
    )

    assert set(result["Medidor"]) == {"PE_4"}
    assert set(result["PI Dia Coleta"]) == {"2026-10-07"}
    assert set(result["PI Status Coleta"]) == {"OK"}
    wlr = result[result["Variavel"] == "WLR"]
    assert wlr["Valor"].tolist() == [12.5]


def test_pi_excel_is_written_only_after_complete_batch(tmp_path: Path, monkeypatch):
    workbook = tmp_path / "pi_extract.xlsx"
    monkeypatch.setattr(
        module,
        "run_pi_collection",
        lambda *_args, **_kwargs: _complete_day("2026-10-07"),
    )

    result = run_pi_collection_for_days(
        tmp_path,
        "config.json",
        tmp_path / "collector.xlsx",
        tmp_path / "period.json",
        workbook,
        ["2026-10-07"],
        retries=0,
    )

    assert workbook.exists()
    assert len(result) == 7


def test_pi_excel_keeps_available_data_for_incomplete_batch(tmp_path: Path, monkeypatch):
    workbook = tmp_path / "pi_extract.xlsx"
    incomplete = _complete_day("2026-10-07")
    incomplete = incomplete[incomplete["Medidor"] != "PE_EO105"]
    monkeypatch.setattr(
        module,
        "run_pi_collection",
        lambda *_args, **_kwargs: incomplete,
    )

    result = run_pi_collection_for_days(
        tmp_path,
        "config.json",
        tmp_path / "collector.xlsx",
        tmp_path / "period.json",
        workbook,
        ["2026-10-07"],
        retries=0,
    )

    assert workbook.exists()
    assert len(result) == 6
