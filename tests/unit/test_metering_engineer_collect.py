from datetime import datetime

from services import metering_engineer_collect


def test_daily_collection_uses_calendar_window_and_propagates_import_status(monkeypatch):
    calls = []
    status_calls = []

    def status_hook(days, use_cache):
        status_calls.append((days, use_cache))
        return {"summary": {"mpfm_missing": 2, "sep_missing": 1}}

    def import_hook(payload):
        calls.append(payload)
        return {
            "ok": False,
            "processed": 0,
            "candidate_count": 4,
            "mpfm_count": 3,
            "sep_count": 1,
            "skipped": 0,
            "log": ["Aviso de pós-checagem"],
        }

    hooks = {
        "metering_engineer_daily_status": status_hook,
        "latest_day_ingestion_process": import_hook,
        "sep_daily_reports_root": lambda: None,
    }
    monkeypatch.setattr(metering_engineer_collect.runtime_hooks, "get", hooks.get)
    script_calls = []

    def run_script(path, **kwargs):
        script_calls.append((path, kwargs))
        return {"ok": True, "elapsed_seconds": 0, "returncode": 0}

    monkeypatch.setattr(metering_engineer_collect, "_run_script", run_script)
    monkeypatch.setattr(
        metering_engineer_collect,
        "_write_reports",
        lambda result: {"html": "report.html", "xlsx": "report.xlsx"},
    )

    result = metering_engineer_collect.run_daily_collection(days=3)

    assert calls[0]["target_day"] == datetime.now().date().isoformat()
    assert calls[0]["days_count"] == 3
    assert status_calls == [(3, True)]
    assert script_calls[0][1]["env"] == {"DPB_RUN_MAIN_DPB_SCRIPT": "0"}
    assert result["total_imported"] == 0
    assert any("4 candidato(s)" in line for line in result["log"])
    assert any("Conferência ampla de lacunas não repetida" in line for line in result["log"])
    assert result["ok"] is False
