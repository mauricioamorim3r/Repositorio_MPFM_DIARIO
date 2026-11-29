import sqlite3
from pathlib import Path

from services.startup_health_service import StartupHealthService


def _create_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    for table in (
        "measurements_curated",
        "processing_runs",
        "ai_conversations",
        "ai_messages",
    ):
        connection.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY)")
    connection.commit()
    connection.close()


def test_startup_health_checks_database_directories_and_live_llm(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_path = tmp_path / "mpfm.db"
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    _create_database(database_path)

    class Response:
        content = "OK"
        model = "gemini-test"

    monkeypatch.setattr(
        "services.ai_assistant.providers_status",
        lambda: {"gemini": True},
    )
    monkeypatch.setattr(
        "services.ai_assistant.ask_ai_sync",
        lambda *args, **kwargs: Response(),
    )

    def connect() -> sqlite3.Connection:
        return sqlite3.connect(database_path, timeout=1)

    result = StartupHealthService(
        db_conn=connect,
        db_path=database_path,
        work_dir=tmp_path,
        upload_dir=uploads,
        output_dir=outputs,
    ).run()

    assert result["status"] == "ok"
    assert result["checks"]["database"]["status"] == "ok"
    assert result["checks"]["directories"]["status"] == "ok"
    assert result["checks"]["llm"]["online"] is True
    assert uploads.is_dir()
    assert outputs.is_dir()
    assert (tmp_path / "startup_health.json").is_file()


def test_startup_health_reports_missing_llm_key(tmp_path: Path, monkeypatch) -> None:
    database_path = tmp_path / "mpfm.db"
    _create_database(database_path)
    monkeypatch.setattr(
        "services.ai_assistant.providers_status",
        lambda: {"gemini": False},
    )

    result = StartupHealthService(
        db_conn=lambda: sqlite3.connect(database_path),
        db_path=database_path,
        work_dir=tmp_path,
        upload_dir=tmp_path / "uploads",
        output_dir=tmp_path / "outputs",
    ).run()

    assert result["status"] == "degraded"
    assert result["checks"]["llm"]["configured"] is False
    assert result["checks"]["llm"]["online"] is False
