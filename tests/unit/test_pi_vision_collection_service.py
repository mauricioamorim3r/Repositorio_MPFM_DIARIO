from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest

from services import pi_vision_collection_service as service


def test_pi_collection_runs_one_day_in_noninteractive_pi_only_mode(monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(
            returncode=0,
            stdout=(
                'PI_COLLECTION_RESULT={"status":"complete","day":"2026-10-07",'
                '"database":{"inserted":80,"updated":0,"unchanged":0,"skipped":0}}\n'
            ),
            stderr="",
        )

    monkeypatch.setattr(service.subprocess, "run", fake_run)
    result = service.collect_pi_vision("2026-10-07")

    command, options = calls[0]
    assert command[command.index("--operation-mode") + 1] == "6"
    assert command[command.index("--date-from") + 1] == "2026-10-07"
    assert command[command.index("--date-to") + 1] == "2026-10-07"
    assert command[command.index("--pi-retries") + 1] == "0"
    assert options["timeout"] >= 30
    assert options["env"]["PYTHONIOENCODING"] == "utf-8"
    assert options["env"]["PYTHONUTF8"] == "1"
    assert result["ok"] is True
    assert result["result"]["database"]["inserted"] == 80


def test_pi_collection_rejects_non_iso_day():
    with pytest.raises(ValueError, match="AAAA-MM-DD"):
        service.collect_pi_vision("07/10/2026")


def test_pi_collection_reports_partial_persistence(monkeypatch):
    monkeypatch.setattr(
        service.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(
            returncode=2,
            stdout=(
                'PI_COLLECTION_RESULT={"status":"partial","missing_meters":["PE_EO105"],'
                '"database":{"inserted":40,"updated":0,"unchanged":0,"skipped":0}}\n'
            ),
            stderr="",
        ),
    )

    result = service.collect_pi_vision("2026-10-07")

    assert result["ok"] is False
    assert result["partial"] is True
    assert result["result"]["missing_meters"] == ["PE_EO105"]
    assert result["result"]["database"]["inserted"] == 40


def test_pi_collection_reports_timeout(monkeypatch):
    def timeout(*_args, **_kwargs):
        raise subprocess.TimeoutExpired("collector", 20, output=b"opening PI")

    monkeypatch.setattr(service.subprocess, "run", timeout)

    result = service.collect_pi_vision("2026-10-07")

    assert result["ok"] is False
    assert "excedeu" in result["error"]
    assert "opening PI" in result["log"]
