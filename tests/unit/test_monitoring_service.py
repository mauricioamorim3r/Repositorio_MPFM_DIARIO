import sqlite3

from services.ops import monitoring_service


def test_monitoring_deviation_uses_corrected_mpfm_mass(tmp_path):
    db_path = tmp_path / "monitoring.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE measurements_active (
            day_ref TEXT, bank TEXT, loop TEXT, tipo TEXT, tag TEXT,
            instrument TEXT, row_kind TEXT, hour_ref TEXT,
            metric_name TEXT, metric_value REAL
        );
        CREATE TABLE mpfm_monitoring_daily (
            id INTEGER PRIMARY KEY, production_date TEXT, bank TEXT, tag TEXT,
            meter_type TEXT, instrument TEXT, loop TEXT, event_occurred TEXT,
            event_type TEXT, event_status TEXT, sensor_redundancy_ptdp TEXT,
            integrity_communication TEXT, new_pvt_result TEXT,
            new_k_factor_implemented TEXT, operation_mode TEXT,
            aligned_separator_test TEXT, observations TEXT,
            created_at TEXT, updated_at TEXT
        );
        """
    )
    rows = [
        ("PE_2", "B10", "Subsea", "MPFM corr Óleo (t)", 11402.508),
        ("PE_2", "B10", "Subsea", "MPFM corr Gás (t)", 717.858),
        ("PE_2", "B10", "Subsea", "MPFM corr Água (t)", 0.0),
        ("PE_2", "B10", "Subsea", "MPFM corr HC (t)", 12127.616),
        ("PE_2", "B10", "Subsea", "MPFM corr Total (t)", 12120.365),
        ("PE_2", "B10", "Subsea", "PVT mass Óleo (t)", 9077.238),
        ("PE_2", "B10", "Subsea", "PVT mass Gás (t)", 3040.993),
        ("Riser_P2", "B08", "Topside", "MPFM corr Óleo (t)", 9935.410),
        ("Riser_P2", "B08", "Topside", "MPFM corr Gás (t)", 2306.278),
        ("Riser_P2", "B08", "Topside", "MPFM corr Água (t)", 0.531),
        ("Riser_P2", "B08", "Topside", "MPFM corr HC (t)", 12241.717),
        ("Riser_P2", "B08", "Topside", "MPFM corr Total (t)", 12242.219),
        ("Riser_P2", "B08", "Topside", "PVT mass Óleo (t)", 9905.300),
        ("Riser_P2", "B08", "Topside", "PVT mass Gás (t)", 3369.840),
    ]
    conn.executemany(
        """
        INSERT INTO measurements_active
        (day_ref, bank, loop, tipo, tag, instrument, row_kind, hour_ref, metric_name, metric_value)
        VALUES ('2026-10-06', ?, '', ?, ?, '', 'daily', '', ?, ?)
        """,
        [(bank, meter_type, tag, metric, value) for tag, bank, meter_type, metric, value in rows],
    )
    conn.commit()
    conn.close()

    def db_conn():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        return connection

    cadastro = {
        "banks_topside": [
            {"ativo": True, "bank_code": "B08", "sistema": "Riser_P2"},
        ],
        "banks_subsea": [
            {"ativo": True, "bank_code": "B10", "sistema": "PE_2", "chega_riser": "Riser_P2"},
        ],
    }
    normalize = lambda value: "".join(char for char in str(value).upper() if char.isalnum())
    monitoring_service.invalidate_months_cache()

    result = monitoring_service.list_monitoring_rows(
        db_conn,
        month="2026-10",
        load_cadastro_fn=lambda: cadastro,
        normalize_tag_name=normalize,
    )

    pe2 = next(row for row in result["rows"] if row["tag"] == "PE_2")
    assert pe2["hc_t"] == 12127.616
    assert pe2["total_t"] == 12120.365
    assert pe2["hc_deviation_pct"] == -0.932
    assert pe2["total_deviation_pct"] == -0.995
