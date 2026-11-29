import sqlite3

import pytest

from services.ops.pi_envelope_service import list_pi_envelope_readings


def _connection():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE pi_vision_readings (
            day_ref TEXT, tag TEXT, variable_name TEXT, channel TEXT,
            group_name TEXT, timestamp TEXT, value REAL, value_text TEXT,
            quality TEXT, source_file TEXT
        )
        """
    )
    conn.executemany(
        """
        INSERT INTO pi_vision_readings VALUES (?,?,?,?,?,?,?,?,?,?)
        """,
        [
            ("2026-10-07", "PE_2", "WLR", "", "Envelope", "2026-10-07T00:00:00", 0.12, None, "Good", "pe2.json"),
            ("2026-10-07", "PE_2", "Meter Status 1", "", "Status", "2026-10-07T00:00:00", None, "Running", "Bad", "pe2.json"),
            ("2026-10-07", "P2", "WLR", "", "Envelope", "2026-10-07T00:00:00", 0.08, None, "Good", "p2.json"),
            ("2026-09-30", "PE_2", "WLR", "", "Envelope", "2026-09-30T00:00:00", 0.10, None, "Good", "old.json"),
        ],
    )
    return conn


def test_pi_envelope_returns_daily_and_detailed_views():
    conn = _connection()
    result = list_pi_envelope_readings(conn, month="2026-10")

    assert result["total_readings"] == 3
    assert result["total_daily_rows"] == 2
    assert result["tags"] == ["P2", "PE_2"]
    assert result["quality_counts"] == {"Bad": 1, "Good": 2}
    pe2 = next(row for row in result["daily_rows"] if row["tag"] == "PE_2")
    assert pe2["quality"] == "Bad"
    assert pe2["values"]["WLR"]["display_value"] == 0.12
    assert pe2["values"]["Meter Status 1"]["display_value"] == "Running"


def test_pi_envelope_filters_tag_and_quality():
    conn = _connection()
    result = list_pi_envelope_readings(conn, month="2026-10", tag="PE_2", quality="Bad")

    assert result["total_readings"] == 1
    assert result["readings"][0]["variable"] == "Meter Status 1"


def test_pi_envelope_rejects_invalid_month():
    with pytest.raises(ValueError, match="Mês inválido"):
        list_pi_envelope_readings(_connection(), month="10/2026")
