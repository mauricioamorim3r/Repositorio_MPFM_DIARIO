import sqlite3

from services.monthly_reports import build_monthly_report_payload, render_monthly_report_html
from services.monthly_reports.monthly_reports_envelope_service import build_envelope_section

GROUPS = [{"key": "PE2_RISERP2", "title": "PE-02 × Riser P2", "subsea_bank": "B10", "subsea_tag": "PE_2",
           "topside_bank": "B08", "topside_tag": "Riser_P2"}]


def _db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE measurements_active (
            row_kind TEXT, day_ref TEXT, hour_ref INTEGER, bank TEXT, tag TEXT, instrument TEXT, tipo TEXT,
            metric_name TEXT, metric_value REAL, is_official INTEGER DEFAULT 1);
        CREATE TABLE pi_vision_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, day_ref TEXT, tag TEXT, variable_name TEXT, channel TEXT,
            group_name TEXT, timestamp TEXT, value REAL, value_text TEXT, quality TEXT);
        CREATE TABLE sep_alignments (production_date TEXT, bank TEXT, mpfm_tag TEXT, sep_meter_id TEXT, is_active INTEGER);
        CREATE TABLE xml042_documents (production_day TEXT, cod_cadastro_poco TEXT, well_operator_name TEXT, subsea_tag TEXT,
            bank TEXT, filename TEXT, status TEXT, generated_at TEXT, payload_json TEXT);
        CREATE TABLE xml042_imported_rows (production_day TEXT, cod_cadastro_poco TEXT, well_operator_name TEXT, subsea_tag TEXT,
            bank TEXT, latest_file_id INTEGER, oil_sm3 REAL, gas_1000sm3 REAL, water_sm3 REAL);
        CREATE TABLE xml042_imported_files (id INTEGER, filename TEXT, import_status TEXT, imported_at TEXT);
        CREATE TABLE validation_issues (id INTEGER PRIMARY KEY, day_ref TEXT, severity TEXT, issue_type TEXT,
            ref_key TEXT, details TEXT, created_at TEXT);
        """
    )
    return conn


def _hours(conn, day, tag, bank, pressure, temperature, total=400.0):
    for hour in range(24):
        for metric, value in (("Pressão (barg)", pressure), ("Temperatura (°C)", temperature), ("MPFM corr Total (t)", total)):
            conn.execute("INSERT INTO measurements_active VALUES ('hourly',?,?,?,?,'','',?,?,1)", (day, hour, bank, tag, metric, value))


def _pi(conn, day, tag, variable, channel, value, quality="Good", group="Process Variables"):
    conn.execute(
        "INSERT INTO pi_vision_readings (day_ref, tag, variable_name, channel, group_name, timestamp, value, quality) VALUES (?,?,?,?,?,?,?,?)",
        (day, tag, variable, channel, group, f"{day}T12:00:00", value, quality),
    )


def test_envelope_section_flags_out_of_range_pi_quality_and_status_codes():
    conn = _db()
    _hours(conn, "2026-10-10", "Riser_P2", "B08", 120.0, 70.0)
    _hours(conn, "2026-10-10", "PE_2", "B10", 500.0, 85.0)
    _pi(conn, "2026-10-10", "P2", "GVF", "Used", 99.0, quality="Bad")
    _pi(conn, "2026-10-10", "P2", "Meter Status 2", "", 128.0, group="Status")
    _pi(conn, "2026-10-10", "PE_2", "GVF", "Used", 40.0)
    _pi(conn, "2026-10-10", "PE_2", "Meter Status 2", "", 0.0, group="Status")

    env = build_envelope_section(conn, "2026-10-01", "2026-10-31", GROUPS)

    assert env["error"] == "" and env["pi_days"] == 1
    points = {p["tag"]: p for p in env["points"]}
    assert points["Riser_P2"]["role"] == "topside" and points["PE_2"]["role"] == "subsea"
    assert points["Riser_P2"]["days_out_of_range"] == 1 and points["Riser_P2"]["params_out"] == {"GVF": 1}
    assert points["PE_2"]["days_out_of_range"] == 0
    assert points["Riser_P2"]["pi_status"]["bad_days"] == ["2026-10-10"]
    assert points["Riser_P2"]["pi_status"]["flags"] == {"Meter Status 2": {"128": 1}}
    assert points["PE_2"]["pi_status"]["flags"] == {}
    assert any(r["tag"] == "Riser_P2" and r["pi_quality"] == "Bad" for r in env["attention_rows"])
    assert env["summary"]["days_out_of_range"] == 1


def test_envelope_section_reports_unknown_tags_and_invalid_window():
    conn = _db()
    custom = [{"title": "X", "subsea_bank": "B99", "subsea_tag": "XYZ", "topside_bank": "B98", "topside_tag": "ABC"}]
    env = build_envelope_section(conn, "2026-10-01", "2026-10-31", custom)
    assert env["error"] and env["skipped_tags"] == ["XYZ", "ABC"]
    too_long = build_envelope_section(conn, "2020-01-01", "2026-10-31", GROUPS)
    assert too_long["error"]


def test_monthly_report_uses_database_separator_metric_names_and_renders_envelope():
    conn = _db()
    _hours(conn, "2026-10-10", "Riser_P2", "B08", 120.0, 70.0)
    _pi(conn, "2026-10-10", "P2", "GVF", "Used", 50.0)
    for metric, value in (("oil_t", 300.0), ("gas_t", 20.0), ("water_t", 1.0)):
        conn.execute("INSERT INTO measurements_active VALUES ('sep','2026-10-10',NULL,'SEP','SEP','','',?,?,1)", (metric, value))
    conn.commit()

    payload = build_monthly_report_payload(
        lambda: conn, month="2026-10", normalize_tag_name=lambda s: str(s).strip().upper(), month_pt={}
    )
    assert payload["summary"]["days_with_sep"] == 1
    assert payload["summary"]["pi_days"] == 1
    assert payload["envelope"]["points"]

    html = render_monthly_report_html(payload)
    assert "Envelope operacional" in html and "<svg" in html
    assert "Qualidade das leituras PI Vision" in html
