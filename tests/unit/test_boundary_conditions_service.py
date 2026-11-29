import io
import sqlite3
from datetime import date

import pytest
from openpyxl import load_workbook

from services.ops import boundary_conditions_service as bcs


def _conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE measurements_active (
            row_kind TEXT, day_ref TEXT, hour_ref INTEGER, bank TEXT, tag TEXT,
            metric_name TEXT, metric_value REAL)"""
    )
    conn.execute(
        """CREATE TABLE pi_vision_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, day_ref TEXT, tag TEXT, variable_name TEXT,
            channel TEXT, group_name TEXT, timestamp TEXT, value REAL, value_text TEXT, quality TEXT)"""
    )
    return conn


def _hours(conn, day, tag, pressure, temperature, total, hours=24, bank="B08"):
    for hour in range(hours):
        for metric, value in (("Pressão (barg)", pressure), ("Temperatura (°C)", temperature), ("MPFM corr Total (t)", total)):
            conn.execute(
                "INSERT INTO measurements_active VALUES ('hourly',?,?,?,?,?,?)",
                (day, hour, bank, tag, metric, value),
            )


def _pi(conn, day, tag, variable, channel, value, quality="Good"):
    conn.execute(
        "INSERT INTO pi_vision_readings (day_ref, tag, variable_name, channel, group_name, timestamp, value, quality) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (day, tag, variable, channel, "Process Variables", f"{day}T12:00:00", value, quality),
    )


@pytest.fixture(autouse=True)
def _clean_jobs():
    bcs._JOBS.clear()
    yield
    bcs._JOBS.clear()


def _row(report, day, tag):
    return next(r for r in report["rows"] if r["day"] == day and r["tag"] == tag)


def test_report_aggregates_hourly_and_pi_values():
    conn = _conn()
    _hours(conn, "2026-10-10", "Riser_P2", 115.0, 80.0, 430.0)
    _pi(conn, "2026-10-10", "P2", "GVF", "Used", 65.2)
    _pi(conn, "2026-10-10", "P2", "Velocity", "Mix", 11.2)
    _pi(conn, "2026-10-10", "P2", "WLR", "Used", 0.001)

    report = bcs.build_boundary_conditions(conn, "2026-10-10", "2026-10-11", ["Riser_P2"])

    assert report["days"] == 2 and len(report["rows"]) == 2
    row = _row(report, "2026-10-10", "Riser_P2")
    assert row["hours_data"] == 24 and row["hours_producing"] == 24
    assert row["pressure_min"] == row["pressure_max"] == 115.0
    assert row["mass_total_corr_t"] == 430.0 * 24
    assert row["flow_total_avg_th"] == 430.0
    assert row["pi"]["GVF"] == 65.2 and row["pi"]["Velocity Mix"] == 11.2
    assert row["pi_collected"] is True
    assert row["status"] == bcs.STATUS_OK
    empty = _row(report, "2026-10-11", "Riser_P2")
    assert empty["status"] == bcs.STATUS_NO_DATA and empty["status_gvf"] == bcs.STATUS_PI_MISSING


def test_status_flags_values_outside_reference_ranges():
    conn = _conn()
    _hours(conn, "2026-10-10", "Riser_P2", 1100.0, 80.0, 100.0)
    _hours(conn, "2026-10-10", "PE_2", 300.0, 80.0, 100.0, bank="B10")
    _pi(conn, "2026-10-10", "PE_2", "GVF", "Used", 97.0)

    report = bcs.build_boundary_conditions(conn, "2026-10-10", "2026-10-10")

    riser = _row(report, "2026-10-10", "Riser_P2")
    assert riser["status_pressure"] == bcs.STATUS_OUT and riser["status"] == bcs.STATUS_OUT
    pe2 = _row(report, "2026-10-10", "PE_2")
    assert pe2["status_gvf"] == bcs.STATUS_OUT and pe2["status"] == bcs.STATUS_OUT
    summary = {item["tag"]: item for item in report["summary"]}
    assert summary["Riser_P2"]["days_out_of_range"] == 1


def test_closed_and_incomplete_days_are_distinguished():
    conn = _conn()
    _hours(conn, "2026-10-10", "Riser_P2", 0.0, 0.0, 0.0)
    _hours(conn, "2026-10-11", "Riser_P2", 110.0, 70.0, 300.0, hours=20)

    report = bcs.build_boundary_conditions(conn, "2026-10-10", "2026-10-11", ["Riser_P2"])

    assert _row(report, "2026-10-10", "Riser_P2")["status"] == bcs.STATUS_NO_PROD
    assert _row(report, "2026-10-11", "Riser_P2")["status"] == bcs.STATUS_PARTIAL


def test_duplicated_hourly_rows_are_not_double_counted():
    conn = _conn()
    _hours(conn, "2026-10-10", "Riser_P2", 110.0, 70.0, 300.0, hours=2)
    _hours(conn, "2026-10-10", "Riser_P2", 110.0, 70.0, 300.0, hours=2)

    row = _row(bcs.build_boundary_conditions(conn, "2026-10-10", "2026-10-10", ["Riser_P2"]), "2026-10-10", "Riser_P2")

    assert row["hours_data"] == 2 and row["mass_total_corr_t"] == 600.0


@pytest.mark.parametrize("date_from, date_to, message", [
    ("10/10/2026", "2026-10-11", "Data inicial inválida"),
    ("2026-10-12", "2026-10-11", "anterior"),
    ("2025-01-01", "2026-10-11", "no máximo"),
])
def test_window_validation(date_from, date_to, message):
    with pytest.raises(ValueError, match=message):
        bcs.build_boundary_conditions(_conn(), date_from, date_to)


def test_unknown_point_is_rejected():
    with pytest.raises(ValueError, match="desconhecido"):
        bcs.build_boundary_conditions(_conn(), "2026-10-10", "2026-10-10", ["XYZ"])


def test_exports_have_expected_content():
    conn = _conn()
    _hours(conn, "2026-10-10", "Riser_P2", 115.5, 80.0, 430.0)
    report = bcs.build_boundary_conditions(conn, "2026-10-10", "2026-10-10", ["Riser_P2"])

    csv_text = bcs.export_csv(report).decode("utf-8-sig")
    lines = csv_text.strip().splitlines()
    assert lines[0].startswith("Data;Banco;Ponto")
    assert "115,5" in lines[1] and "2026-10-10" in lines[1]

    workbook = load_workbook(io.BytesIO(bcs.export_xlsx(report)))
    assert workbook.sheetnames == ["Condições de contorno", "Resumo por ponto", "Faixas de referência", "Notas"]
    assert workbook["Condições de contorno"].max_row == 2
    assert bcs.export_filename(report, "xlsx") == "condicoes_contorno_2026-10-10_2026-10-10.xlsx"


class _SharedConn:
    """Conexão em memória reutilizável: close() é no-op para o serviço poder abrir/fechar por dia."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, *args):
        return self._conn.execute(*args)

    def close(self):
        pass


def test_collection_job_skips_existing_days_and_reports_failures():
    conn = _conn()
    _pi(conn, "2026-10-09", "P2", "GVF", "Used", 10.0)
    calls = []

    def collector(day):
        calls.append(day)
        if day == "2026-10-11":
            return {"ok": False, "error": "PI indisponível"}
        if day == "2026-10-12":
            return {"ok": False, "partial": True, "error": "Coleta parcial"}
        return {"ok": True, "result": {"rows": 42}}

    job = bcs.start_collection_job(
        "2026-10-09", "2026-10-12", force=False, conn_factory=lambda: _SharedConn(conn),
        collector=collector, today=date(2026, 10, 22), run_async=False,
    )

    statuses = {item["day"]: item["status"] for item in job["days"]}
    assert statuses == {"2026-10-09": "skipped", "2026-10-10": "ok", "2026-10-11": "error", "2026-10-12": "partial"}
    assert calls == ["2026-10-10", "2026-10-11", "2026-10-12"]
    assert job["status"] == "done" and job["done"] == 4


def test_collection_job_force_recollects_existing_day():
    conn = _conn()
    _pi(conn, "2026-10-09", "P2", "GVF", "Used", 10.0)
    calls = []

    bcs.start_collection_job(
        "2026-10-09", "2026-10-09", force=True, conn_factory=lambda: _SharedConn(conn),
        collector=lambda day: calls.append(day) or {"ok": True, "result": {}},
        today=date(2026, 10, 22), run_async=False,
    )

    assert calls == ["2026-10-09"]


def test_collection_window_rules():
    kwargs = dict(force=False, conn_factory=_conn, collector=lambda d: {"ok": True}, run_async=False)
    with pytest.raises(ValueError, match="futuras"):
        bcs.start_collection_job("2026-10-20", "2026-10-25", today=date(2026, 10, 22), **kwargs)
    with pytest.raises(ValueError, match="no máximo 31"):
        bcs.start_collection_job("2026-08-01", "2026-10-01", today=date(2026, 10, 22), **kwargs)


def test_only_one_collection_at_a_time_and_cancel():
    bcs._JOBS["running"] = {"id": "running", "status": "running", "started_at": "2026-10-22T10:00:00",
                            "_cancel": __import__("threading").Event()}
    with pytest.raises(RuntimeError, match="em andamento"):
        bcs.start_collection_job("2026-10-20", "2026-10-20", force=False, conn_factory=_conn,
                                 collector=lambda d: {"ok": True}, today=date(2026, 10, 22), run_async=False)
    assert bcs.cancel_collection_job("running")["id"] == "running"
    assert bcs._JOBS["running"]["_cancel"].is_set()
    assert bcs.cancel_collection_job("missing") is None
