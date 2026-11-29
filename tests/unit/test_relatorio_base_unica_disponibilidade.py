import sys
import types
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.automacao_routes import register_automacao_routes

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "AUTOMACAO_HTML" / "EXCEL_GERADOS" / "BASE_UNICA_TOTAL.xlsx"
MASTER_ALT = ROOT / "AUTOMACAO_HTML" / "BASE_UNICA_TOTAL.xlsx"

pytestmark = pytest.mark.skipif(not (MASTER.exists() or MASTER_ALT.exists()), reason="consolidado ausente")


@pytest.fixture()
def client(monkeypatch):
    fake = types.ModuleType("gerar_base_unica_standalone")
    fake.DAYS_COUNT = 5
    fake.read_master_base_unica = lambda path: pd.DataFrame(
        {"ProductionDate": ["2026-08-22", "2026-08-23", "2026-08-24", "2026-08-24"]}
    )
    monkeypatch.setitem(sys.modules, "gerar_base_unica_standalone", fake)
    app = FastAPI()
    register_automacao_routes(app, {"db_path": ROOT / "data" / "mpfm_local.db"})
    return TestClient(app)


def test_disponibilidade_sem_dias_no_mes(client):
    r = client.get("/api/automacao/relatorio-base-unica/disponibilidade", params={"date_from": "2026-10-01", "date_to": "2026-10-31"})
    assert r.status_code == 200
    body = r.json()
    assert body["days_in_range"] == 0
    assert body["first_day"] == "2026-08-22" and body["last_day"] == "2026-08-24"
    assert body["total_days"] == 3


def test_disponibilidade_com_dias(client):
    r = client.get("/api/automacao/relatorio-base-unica/disponibilidade", params={"date_from": "2026-08-01", "date_to": "2026-08-31"})
    assert r.json()["days_in_range"] == 3


def test_relatorio_sem_dias_explica_cobertura(client):
    r = client.get("/api/automacao/relatorio-base-unica", params={"date_from": "2026-10-01", "date_to": "2026-10-31"})
    assert r.status_code == 422
    assert "2026-08-22 a 2026-08-24" in r.json()["detail"]
