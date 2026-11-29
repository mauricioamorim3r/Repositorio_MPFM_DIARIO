from __future__ import annotations

import pandas as pd

from AUTOMACAO_HTML.gerar_base_unica_standalone import (
    PI_CONTOUR_VARIABLES as COLLECTOR_VARIABLES,
    PI_DAILY_CONTROL_CALC_MODE_METERS,
    PI_DAILY_CONTROL_EXPECTED_CALC_FIELDS,
    PI_DAILY_CONTROL_EXPECTED_FIELDS,
    _load_daily_control_v5_extract,
    find_missing_pi_fields,
)
from services.importing.pi_vision_import_service import PI_CONTOUR_VARIABLES as IMPORT_VARIABLES
from services.ops.pi_envelope_service import display_key


def _rows(meter: str, fields) -> list[dict]:
    return [
        {"PI Dia Coleta": "2026-10-20", "Medidor": meter, "Variavel": variable, "Canal": channel, "Valor": 1}
        for variable, channel in fields
    ]


def test_collector_and_importer_accept_the_same_variables():
    assert set(COLLECTOR_VARIABLES) == set(IMPORT_VARIABLES)
    expected = {variable for variable, _ in PI_DAILY_CONTROL_EXPECTED_FIELDS + PI_DAILY_CONTROL_EXPECTED_CALC_FIELDS}
    assert expected <= set(IMPORT_VARIABLES)


def test_missing_fields_respects_meters_without_calculation_modes():
    riser = _rows("P4", PI_DAILY_CONTROL_EXPECTED_FIELDS)
    subsea = _rows("PE_2", PI_DAILY_CONTROL_EXPECTED_FIELDS + PI_DAILY_CONTROL_EXPECTED_CALC_FIELDS)
    assert "P4" not in PI_DAILY_CONTROL_CALC_MODE_METERS

    assert find_missing_pi_fields(pd.DataFrame(riser + subsea), ["2026-10-20"]) == {}


def test_missing_fields_reports_absent_display_values():
    rows = [
        row for row in _rows("PE_2", PI_DAILY_CONTROL_EXPECTED_FIELDS + PI_DAILY_CONTROL_EXPECTED_CALC_FIELDS)
        if not (row["Variavel"] == "Oil Rate" and row["Canal"] == "t/h") and row["Variavel"] != "Live PVT"
    ]

    assert find_missing_pi_fields(pd.DataFrame(rows), ["2026-10-20"]) == {"PE_2": ["Oil Rate t/h", "Live PVT"]}


def test_daily_control_loader_emits_flow_density_status_and_modes(tmp_path):
    history = tmp_path / "daily_control.xlsx"
    common = {
        "RunID": ["run"], "ExtractionDateTime": ["2026-10-20T13:45:41-03:00"],
        "PeriodStart": ["20/10/2026 00:00:00"], "PeriodEnd": ["20/10/2026 23:59:59"],
        "Medidor": ["PE_2"], "Tag": ["18FT0506"], "Tipo": ["SUBSEA"], "SourceFile": ["pe2.json"],
    }
    sheets = {
        "FlowRates": {"OilRate_m3h": [741.66], "OilRate_th": [468.31]},
        "Envelope": {"Density_kgm3": [597.69], "DensityGamma_kgm3": [606.24], "Velocity_Liq_ms": [24.9]},
        "Status": {"OverallStatus": ["GOOD"], "StreamStatus": [2], "PVTWarning": [0]},
        "CalculationModes": {"LivePVT": ["ON"], "WaterDensityInputMode": [0]},
    }
    with pd.ExcelWriter(history, engine="openpyxl") as writer:
        for sheet, columns in sheets.items():
            pd.DataFrame({**common, **columns}).to_excel(writer, sheet_name=sheet, index=False)

    result = _load_daily_control_v5_extract(
        history,
        pd.Timestamp("2026-10-20 00:00:00").to_pydatetime(),
        pd.Timestamp("2026-10-20 23:59:59").to_pydatetime(),
    )
    got = {(row["Variavel"], row["Canal"]): row["Valor"] for _, row in result.iterrows()}

    assert got[("Oil Rate", "m3/h")] == 741.66
    assert got[("Oil Rate", "t/h")] == 468.31
    assert got[("Density", "Mixture")] == 597.69
    assert got[("Density", "Gamma")] == 606.24
    assert got[("Velocity", "Liquid")] == 24.9
    assert got[("Stream Status", "")] == 2
    assert got[("PVT Warning", "")] == 0
    assert got[("Live PVT", "")] == "ON"
    assert got[("Water Density Input", "")] == 0


def test_envelope_display_key_separates_channels_and_modes():
    assert display_key("Velocity", "Mix", "Other") == "Velocity Mix"
    assert display_key("WLR", "Used", "Measured Fractions") == "WLR"
    assert display_key("Water Conductivity Input", "Input", "Process Variables") == "Water Conductivity Input"
    assert display_key("Water Conductivity Input", "", "Calculation Modes") == "Water Conductivity Input Mode"
    assert display_key("Oil Rate", "t/h", "Uncorrected Flow Rates") == "Oil Rate t/h"
