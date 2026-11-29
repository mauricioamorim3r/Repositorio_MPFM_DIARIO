import sqlite3
from datetime import date

from services import hourly_gap_notifier as notifier


def _conn(hours_by_bank_day):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE measurements_active (bank TEXT, day_ref TEXT, hour_ref INTEGER, row_kind TEXT)")
    for (bank, day), hours in hours_by_bank_day.items():
        for hour in hours:
            conn.execute("INSERT INTO measurements_active VALUES (?,?,?,'hourly')", (bank, day, hour))
    return conn


def _setup(monkeypatch, tmp_path, received):
    zips = tmp_path / "zips"
    zips.mkdir()
    for name in received:
        (zips / name).write_bytes(b"zip")
    monkeypatch.setattr(notifier, "RECEIVED_ZIP_DIR", zips)
    monkeypatch.setattr(notifier, "ROOT", tmp_path / "root")


def test_gap_requires_received_zip_and_missing_file(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, received=["23-10.zip"])
    full = list(range(24))
    conn = _conn(
        {
            ("B05", "2026-10-21"): [h for h in full if h != 23],
            ("B05", "2026-10-22"): full,
            ("B05", "2026-10-23"): full,
            ("B05", "2026-10-24"): full[:23],
        }
    )

    found = notifier.find_hourly_gaps(conn, today=date(2026, 10, 26), lookback_days=7)

    gaps = [(g["bank"], g["day"], g["hour"], g["filename"], g["zip_name"]) for g in found["gaps"]]
    assert gaps == [("B05", "2026-10-21", 23, "B05_MPFM_Hourly-20261022-000000+0000.pdf", "23-10.zip")]
    # 24/10 h23 vem no ZIP 26-10, ainda não recebido: pendente, não lacuna.
    assert any(p["day"] == "2026-10-24" and p["hour"] == 23 and p["zip_name"] == "26-10.zip" for p in found["pending"])


def test_file_on_disk_is_not_a_gap(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, received=["23-10.zip"])
    hourly = tmp_path / "root" / "3.1.4_18-FT-1506 PE 4 - Subsea B05" / "2026" / "10. Outubro" / "Hourly"
    hourly.mkdir(parents=True)
    (hourly / "B05_MPFM_Hourly-20261022-000000+0000.pdf").write_bytes(b"pdf")
    conn = _conn({("B05", "2026-10-21"): list(range(23))})

    found = notifier.find_hourly_gaps(conn, today=date(2026, 10, 22), lookback_days=3)

    assert found["gaps"] == []
    assert [g["filename"] for g in found["not_imported"]] == ["B05_MPFM_Hourly-20261022-000000+0000.pdf"]


def test_notify_sends_once_per_zip_and_records_notice(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, received=["23-10.zip"])
    conn = _conn({("B05", "2026-10-21"): list(range(23))})
    calls = []

    def fake_worker(payload):
        calls.append(payload)
        return {"ok": True, "mode": payload["mode"], "to": "sender@example.com"}

    first = notifier.notify_gaps(conn, "draft", today=date(2026, 10, 22), worker=fake_worker, lookback_days=1)
    second = notifier.notify_gaps(conn, "draft", today=date(2026, 10, 22), worker=fake_worker, lookback_days=1)

    assert len(calls) == 1 and calls[0]["zip_name"] == "23-10.zip" and calls[0]["mode"] == "draft"
    assert "B05_MPFM_Hourly-20261022-000000+0000.pdf" in calls[0]["body"]
    assert first["gaps_new"] == 1 and second["gaps_new"] == 0 and second["replies"] == []


def test_failed_reply_is_not_recorded_and_off_mode_does_not_call_worker(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, received=["23-10.zip"])
    conn = _conn({("B05", "2026-10-21"): list(range(23))})

    failed = notifier.notify_gaps(
        conn, "send", today=date(2026, 10, 22), worker=lambda p: {"ok": False, "error": "x"}, lookback_days=1
    )
    assert failed["replies"][0]["ok"] is False
    assert notifier.notify_gaps(conn, "draft", today=date(2026, 10, 22), worker=lambda p: {"ok": True}, lookback_days=1)["gaps_new"] == 1

    conn2 = _conn({("B05", "2026-10-21"): list(range(23))})
    off = notifier.notify_gaps(conn2, "off", today=date(2026, 10, 22), worker=lambda p: 1 / 0, lookback_days=1)
    assert off["replies"] == [] and off["gaps_new"] == 1


def test_reply_mode_defaults_to_draft(monkeypatch):
    monkeypatch.delenv("MPFM_GAP_REPLY_MODE", raising=False)
    assert notifier.reply_mode(None) == "draft"
    assert notifier.reply_mode("SEND") == "send"
    assert notifier.reply_mode("qualquer") == "draft"
