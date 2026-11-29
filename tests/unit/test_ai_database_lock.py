import sqlite3
import threading
import time
from pathlib import Path

from routes.ai_routes import _ai_database_http_error
from services.db_scope import open_db_connection


def test_ai_database_connection_waits_for_a_short_write_lock(tmp_path: Path) -> None:
    database_path = tmp_path / "ai.db"
    holder = sqlite3.connect(database_path, check_same_thread=False)
    holder.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY, content TEXT)")
    holder.execute("BEGIN IMMEDIATE")
    holder.execute("INSERT INTO messages(content) VALUES('holder')")

    def release_lock() -> None:
        time.sleep(0.2)
        holder.commit()
        holder.close()

    release_thread = threading.Thread(target=release_lock)
    release_thread.start()
    connection = open_db_connection(database_path)
    try:
        connection.execute("INSERT INTO messages(content) VALUES('assistant')")
        connection.commit()
        count = connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    finally:
        connection.close()
        release_thread.join()

    assert count == 2


def test_ai_database_lock_returns_actionable_service_unavailable() -> None:
    error = _ai_database_http_error(sqlite3.OperationalError("database is locked"))

    assert error.status_code == 503
    assert "ocupado" in error.detail
