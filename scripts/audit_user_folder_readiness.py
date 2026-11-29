from __future__ import annotations

import collections
from datetime import datetime, timedelta
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.importing.input_classification_service import inspect_txt_content
from services.importing.sep_folder_scan_service import scan_sep_folder


ROOT = Path(r"C:\Users\mauri\OneDrive\Desktop\24")
NAME_RE = re.compile(r"(?:B\d{2}_MPFM_(?:Daily|Hourly)-\d{8}-\d{6}|Run_24Hours[12]-1\.\d{14})", re.I)
PDF_RE = re.compile(r"(?P<bank>B\d{2})_MPFM_(?P<kind>Daily|Hourly)-(?P<date>\d{8})-(?P<time>\d{6})", re.I)
TXT_RE = re.compile(r"^Run_24Hours(?P<series>[12])-1\.(?P<stamp>\d{14})", re.I)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    files = [p for p in ROOT.rglob("*") if p.is_file()]
    inventory = collections.Counter(p.suffix.lower() for p in files)
    candidates = [p for p in files if NAME_RE.search(p.name)]
    records = []
    for p in candidates:
        rec = {"name": p.name, "relative_path": str(p.relative_to(ROOT)), "ext": p.suffix.lower(), "bytes": p.stat().st_size, "sha256": sha256(p)}
        pm = PDF_RE.search(p.name)
        tm = TXT_RE.search(p.name)
        if pm:
            rec.update(kind=pm.group("kind").lower(), bank=pm.group("bank").upper(), stamp=pm.group("date") + pm.group("time"))
        elif tm:
            rec.update(kind="txt24h" + tm.group("series"), stamp=tm.group("stamp"))
            info = inspect_txt_content(p)
            rec.update(file_type=info.get("file_type"), meter_id=info.get("meter_id"), content_date=info.get("content_date"), report_start=info.get("report_start"), report_end=info.get("report_end"), time_source=info.get("time_source"), unit=info.get("unit"))
        records.append(rec)
    hashes = collections.defaultdict(list)
    for rec in records:
        hashes[rec["sha256"]].append(rec["relative_path"])
    duplicate_content = [paths for paths in hashes.values() if len(paths) > 1]
    summary = {
        "source_root": str(ROOT),
        "inventory": dict(sorted(inventory.items())),
        "total_files": len(files),
        "recognized_candidates": len(candidates),
        "candidate_extensions": dict(collections.Counter(r["ext"] for r in records)),
        "candidate_months_by_filename": dict(sorted(collections.Counter(r["stamp"][:6] for r in records).items())),
        "pdf_groups": dict(sorted(collections.Counter(f"{r.get('bank')}|{r.get('kind')}|{r['stamp'][:8]}" for r in records if r["ext"] == ".pdf").items())),
        "txt_groups": dict(sorted(collections.Counter(f"{r.get('kind')}|{r.get('content_date') or 'NO_CONTENT_DATE'}|{r.get('meter_id') or 'NO_METER'}" for r in records if r["ext"] == ".txt").items())),
        "duplicate_content_groups": duplicate_content,
        "records": records,
    }
    _, selected, sep_preview = scan_sep_folder(
        ROOT,
        date_from="2026-09-01",
        date_to="2026-09-04",
        include_incomplete_days=False,
    )
    summary["sep_scan_2026_09_01_to_04"] = {
        "stats": sep_preview["stats"],
        "days": [
            {
                "date": day["date"],
                "phases": day["phase_labels"],
                "file_count": len(day["items"]),
                "files": [item["name"] for item in day["items"]],
            }
            for day in sep_preview["days"]
        ],
        "skipped": sep_preview["skipped"],
        "warnings": sep_preview["warnings"],
        "selected_count": len(selected),
    }
    _, march_selected, march_preview = scan_sep_folder(
        ROOT,
        date_from="2026-03-01",
        date_to="2026-03-01",
        include_incomplete_days=False,
    )
    summary["sep_scan_2026_03_01"] = {
        "stats": march_preview["stats"],
        "days": [
            {"date": day["date"], "phases": day["phase_labels"], "files": len(day["items"])}
            for day in march_preview["days"]
        ],
        "skipped": march_preview["skipped"],
        "selected_count": len(march_selected),
    }
    b10_march = []
    for rec in records:
        if rec["ext"] != ".pdf" or rec.get("bank") != "B10":
            continue
        parsed = PDF_RE.search(rec["name"])
        dt = datetime.strptime(parsed.group("date") + parsed.group("time"), "%Y%m%d%H%M%S")
        kind = parsed.group("kind").lower()
        production_day = (dt.date() - timedelta(days=1)) if kind == "daily" else (dt - timedelta(hours=1)).date()
        if production_day.isoformat() == "2026-03-01":
            b10_march.append({"kind": kind, "hour": None if kind == "daily" else (dt - timedelta(hours=1)).hour, "name": rec["name"], "path": rec["relative_path"], "sha256": rec["sha256"]})
    hours = sorted({item["hour"] for item in b10_march if item["kind"] == "hourly"})
    summary["b10_mpfm_2026_03_01"] = {
        "daily_files": [item for item in b10_march if item["kind"] == "daily"],
        "hourly_unique_slots": len(hours),
        "missing_hours": sorted(set(range(24)) - set(hours)),
        "hourly_candidate_files": len([item for item in b10_march if item["kind"] == "hourly"]),
        "duplicate_hour_candidates": {
            str(hour): [item["path"] for item in b10_march if item["kind"] == "hourly" and item["hour"] == hour]
            for hour in hours
            if len([item for item in b10_march if item["kind"] == "hourly" and item["hour"] == hour]) > 1
        },
    }
    out = Path("docs/auditoria_20260914/user_folder_import_readiness.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in {"records", "duplicate_content_groups", "txt_groups"}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
