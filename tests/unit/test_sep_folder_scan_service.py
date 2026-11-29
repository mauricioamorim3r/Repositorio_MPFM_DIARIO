from services.importing.sep_folder_scan_service import iter_search_roots


def test_sep_scan_roots_are_limited_to_requested_daily_report_days(tmp_path):
    root = tmp_path / "Daily Reports"
    target_fc13 = (
        root
        / "2026"
        / "10. Outubro"
        / "FPSO-Bacalhau_Daily reports_2026-10-06"
        / "01 - CV_Reports"
        / "FC13"
    )
    target_fc14 = (
        root
        / "2026"
        / "10. Outubro"
        / "FPSO-Bacalhau_Daily reports_2026-10-07"
        / "01 - CV_Reports"
        / "FC14"
    )
    older_fc13 = (
        root
        / "2026"
        / "09. Setembro"
        / "FPSO-Bacalhau_Daily reports_2026-09-30"
        / "01 - CV_Reports"
        / "FC13"
    )
    for folder in (target_fc13, target_fc14, older_fc13):
        folder.mkdir(parents=True)

    roots = iter_search_roots(
        root,
        ["FC13", "FC14", "FC17"],
        date_from="2026-10-06",
        date_to="2026-10-08",
    )

    assert roots == [target_fc13.resolve(), target_fc14.resolve()]
