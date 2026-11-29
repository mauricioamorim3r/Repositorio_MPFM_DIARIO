import sqlite3
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.monthly_reports_routes import register_monthly_reports_routes
from services.monthly_reports.monthly_reports_pi_service import missing_pi_days, prepare_pi_collection
from services.ops import boundary_conditions_service as bcs


class _NoClose:
    """Conexão em memória compartilhada: o serviço fecha a conexão a cada uso, em produção cada chamada abre uma nova."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, *args, **kwargs):
        return self._conn.execute(*args, **kwargs)

    def close(self):
        pass


def _conn_with_pi(*days):
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE pi_vision_readings (id INTEGER PRIMARY KEY, day_ref TEXT, tag TEXT, variable_name TEXT)")
    for day in days:
        conn.execute("INSERT INTO pi_vision_readings (day_ref, tag, variable_name) VALUES (?, 'P2', 'GVF')", (day,))
    conn.commit()
    return _NoClose(conn)


def test_missing_days_stop_at_yesterday_and_skip_collected_days():
    conn = _conn_with_pi("2026-10-02", "2026-10-04")
    days = missing_pi_days(conn, "2026-10-01", "2026-10-31", today=date(2026, 10, 6))
    assert days == ["2026-10-01", "2026-10-03", "2026-10-05"]
    assert missing_pi_days(conn, "2026-10-06", "2026-10-31", today=date(2026, 10, 6)) == []


def test_prepare_starts_job_for_the_window_of_missing_days():
    conn = _conn_with_pi("2026-10-02")
    calls = []

    def fake_start(date_from, date_to, **kwargs):
        calls.append((date_from, date_to, kwargs["force"]))
        return {"id": "job1", "status": "running", "total": 4, "done": 0, "days": []}

    result = prepare_pi_collection(lambda: conn, "2026-10-01", "2026-10-31", today=date(2026, 10, 5), start_job=fake_start)
    assert result["needs_collection"] and result["missing_days"] == ["2026-10-01", "2026-10-03", "2026-10-04"]
    assert calls == [("2026-10-01", "2026-10-04", False)]
    assert result["job"]["id"] == "job1" and not result["busy"]


def test_prepare_does_nothing_when_every_day_has_pi():
    conn = _conn_with_pi("2026-10-01", "2026-10-02")

    def must_not_start(*args, **kwargs):
        raise AssertionError("não deveria iniciar coleta")

    result = prepare_pi_collection(lambda: conn, "2026-10-01", "2026-10-02", today=date(2026, 10, 5), start_job=must_not_start)
    assert result["needs_collection"] is False and result["job"] is None


def test_prepare_attaches_to_running_job_and_clips_long_windows():
    conn = _conn_with_pi()
    running = {"id": "old", "status": "running", "days": []}

    def busy(*args, **kwargs):
        raise RuntimeError("Já existe uma coleta de janela em andamento.")

    result = prepare_pi_collection(lambda: conn, "2026-10-01", "2026-10-05", today=date(2026, 10, 10), start_job=busy, get_job=lambda: running)
    assert result["busy"] and result["job"] is running and "andamento" in result["message"]

    seen = []
    prepare_pi_collection(lambda: conn, "2026-01-01", "2026-03-31", today=date(2026, 4, 5),
                          start_job=lambda f, t, **kw: seen.append((f, t)) or {"id": "x", "status": "running"})
    assert seen == [("2026-03-01", "2026-03-31")]


@pytest.fixture()
def client(monkeypatch):
    conn = _conn_with_pi("2026-10-02")
    started = []
    monkeypatch.setattr(
        bcs, "start_collection_job",
        lambda date_from, date_to, **kw: started.append((date_from, date_to)) or {"id": "j", "status": "running", "total": 1, "done": 0, "days": []},
    )
    monkeypatch.setattr("services.monthly_reports.monthly_reports_pi_service.date", type("D", (date,), {"today": staticmethod(lambda: date(2026, 10, 5))}))
    app = FastAPI()
    register_monthly_reports_routes(app, {"db_conn": lambda: conn, "normalize_tag_name": lambda s: s, "month_pt": {}})
    return TestClient(app), started


def test_prepare_route_uses_month_period_and_validates_input(client):
    http, started = client
    ok = http.post("/api/monthly-reports/prepare", json={"month": "2026-10"})
    assert ok.status_code == 200 and ok.json()["missing_days"] == ["2026-10-01", "2026-10-03", "2026-10-04"]
    assert started == [("2026-10-01", "2026-10-04")]
    assert http.post("/api/monthly-reports/prepare", json={"month": "2026/10"}).status_code == 400
