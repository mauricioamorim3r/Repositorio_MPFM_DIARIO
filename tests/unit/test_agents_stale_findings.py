import sqlite3

from services.agents import a1_vigia_arquivos, a2_completude
from services.agents.agent_findings_service import list_findings, record_finding


def _db_factory(tmp_path):
    db_path = tmp_path / "agents.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE source_files_raw (unit_code TEXT, detected_type TEXT, content_date TEXT);
        CREATE TABLE measurements_curated (bank TEXT, day_ref TEXT, row_kind TEXT, hour_ref INTEGER);
        """
    )
    conn.commit()
    conn.close()

    def factory():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        return connection

    return factory


def _open_keys(factory, agent_code):
    conn = factory()
    try:
        return {item["item_key"] for item in list_findings(conn, agent_code=agent_code)}
    finally:
        conn.close()


def test_a1_resolves_previous_open_finding_when_file_arrives(tmp_path):
    factory = _db_factory(tmp_path)
    conn = factory()
    record_finding(conn, agent_code="A1", item_key="2026-09-29|B03|daily", title="old")
    record_finding(conn, agent_code="A1", item_key="2026-09-30|B05|hourly", title="still missing")
    rows = [(bank, kind, "2026-10-18") for bank in a1_vigia_arquivos.EXPECTED_BANKS for kind in ("daily", "hourly")]
    rows.append(("B03", "daily", "2026-09-29"))
    conn.executemany("INSERT INTO source_files_raw VALUES (?,?,?)", rows)
    conn.commit()
    conn.close()

    result = a1_vigia_arquivos.run(factory, day_ref="2026-10-18")

    assert result["resolved_previous"] == ["2026-09-29|B03|daily"]
    assert _open_keys(factory, "A1") == {"A1|2026-09-30|B05|hourly"}


def test_a2_resolves_previous_open_finding_only_when_day_is_complete(tmp_path):
    factory = _db_factory(tmp_path)
    conn = factory()
    record_finding(conn, agent_code="A2", item_key="2026-10-14|B03", title="old")
    record_finding(conn, agent_code="A2", item_key="2026-10-14|B05", title="still incomplete")
    rows = [(bank, "2026-10-18", "hourly", hour) for bank in a1_vigia_arquivos.EXPECTED_BANKS for hour in range(24)]
    rows.extend(("B03", "2026-10-14", "hourly", hour) for hour in range(24))
    rows.extend(("B05", "2026-10-14", "hourly", hour) for hour in range(23))
    conn.executemany("INSERT INTO measurements_curated VALUES (?,?,?,?)", rows)
    conn.commit()
    conn.close()

    result = a2_completude.run(factory, day_ref="2026-10-18")

    assert result["resolved_previous"] == ["2026-10-14|B03"]
    assert _open_keys(factory, "A2") == {"A2|2026-10-14|B05"}
