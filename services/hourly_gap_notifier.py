"""Detecta PDFs horários MPFM que não vieram nos ZIPs do e-mail e responde ao remetente.

Regra de nomes (verificada nos ZIPs recebidos): o arquivo `Bxx_MPFM_Hourly-AAAAMMDD-HH0000` cobre a hora
anterior (HH-1:00 a HH:00) e vem no ZIP `DD-MM.zip` do dia seguinte ao do carimbo. Portanto a hora h do
dia D está no arquivo de carimbo D h+1:00 (h=23 -> D+1 00:00), enviado no ZIP de (data do carimbo + 1).

Só é lacuna quando: a hora não está no banco, o ZIP que deveria trazê-la já foi recebido e o PDF não
existe nas pastas dos medidores. O aviso é registrado por arquivo para não repetir.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = (
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "3.1 Registros Diarios MPFM"
)
RECEIVED_ZIP_DIR = ROOT / "Zip" / "Registros Automacao Email"
WORKER = Path(__file__).with_name("outlook_reply_worker.py")
VALID_MODES = ("off", "draft", "send")


def reply_mode(explicit: str | None = None) -> str:
    mode = (explicit or os.environ.get("MPFM_GAP_REPLY_MODE") or "draft").strip().lower()
    return mode if mode in VALID_MODES else "draft"


def _stamp(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day) + timedelta(hours=hour + 1)


def _filename(bank: str, stamp: datetime) -> str:
    return f"{bank}_MPFM_Hourly-{stamp:%Y%m%d-%H%M%S}+0000.pdf"


def _file_on_disk(bank: str, filename: str) -> bool:
    for folder in ROOT.glob(f"3.1.*{bank}"):
        if next(folder.glob(f"*/*/Hourly/{filename}"), None) is not None:
            return True
    return False


def find_hourly_gaps(conn, today: date | None = None, lookback_days: int = 14) -> dict:
    """Lacunas reais (ZIP já recebido e PDF ausente) e horas só pendentes ou já presentes em disco."""
    today = today or date.today()
    start = today - timedelta(days=lookback_days)
    end = today - timedelta(days=1)
    rows = conn.execute(
        "SELECT bank, day_ref, hour_ref FROM measurements_active "
        "WHERE row_kind='hourly' AND day_ref BETWEEN ? AND ? GROUP BY 1,2,3",
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    have: dict[tuple[str, str], set[int]] = {}
    banks: set[str] = set()
    for bank, day_ref, hour in rows:
        banks.add(bank)
        try:
            have.setdefault((bank, day_ref), set()).add(int(hour))
        except (TypeError, ValueError):
            continue
    banks = {b for b in banks if b != "SEP" and b.startswith("B")}

    gaps: list[dict] = []
    pending: list[dict] = []
    not_imported: list[dict] = []
    cursor = start
    while cursor <= end:
        for bank in sorted(banks):
            present = have.get((bank, cursor.isoformat()), set())
            for hour in range(24):
                if hour in present:
                    continue
                stamp = _stamp(cursor, hour)
                zip_name = f"{(stamp.date() + timedelta(days=1)):%d-%m}.zip"
                item = {
                    "bank": bank,
                    "day": cursor.isoformat(),
                    "hour": hour,
                    "filename": _filename(bank, stamp),
                    "zip_name": zip_name,
                }
                if not (RECEIVED_ZIP_DIR / zip_name).exists():
                    pending.append(item)
                elif _file_on_disk(bank, item["filename"]):
                    not_imported.append(item)
                else:
                    gaps.append(item)
        cursor += timedelta(days=1)
    return {"gaps": gaps, "pending": pending, "not_imported": not_imported}


def ensure_table(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS hourly_gap_notices ("
        "filename TEXT PRIMARY KEY, bank TEXT, day_ref TEXT, hour_ref INTEGER, zip_name TEXT, "
        "mode TEXT, notified_at TEXT)"
    )
    conn.commit()


def _already_notified(conn, filename: str) -> bool:
    return conn.execute("SELECT 1 FROM hourly_gap_notices WHERE filename = ?", (filename,)).fetchone() is not None


def compose_reply(zip_name: str, gaps: list[dict]) -> str:
    lines = []
    for gap in sorted(gaps, key=lambda g: (g["day"], g["hour"], g["bank"])):
        day = date.fromisoformat(gap["day"])
        lines.append(
            f" - {gap['bank']}: {gap['filename']}  (hour {gap['hour']:02d}:00-{(gap['hour'] + 1) % 24:02d}:00 of {day:%d/%m/%Y})"
        )
    return (
        "Hello,\n\n"
        f"While processing the MPFM report package {zip_name}, we noticed the hourly file(s) below were not included "
        "in the ZIP (nor received in any other package):\n\n"
        + "\n".join(lines)
        + "\n\nCould you please re-send them when possible? The daily reports are not affected, "
        "but the hourly series has a gap for the periods above.\n\n"
        "Thank you,\nBest regards\n\n"
    )


def _call_worker(payload: dict, timeout: int = 120) -> dict:
    proc = subprocess.run(
        [sys.executable, str(WORKER), json.dumps(payload)],
        capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace",
    )
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:
        return {"ok": False, "error": (proc.stderr or proc.stdout or "sem resposta do worker")[-400:]}


def notify_gaps(
    conn, mode: str | None = None, today: date | None = None, worker=_call_worker, lookback_days: int = 14
) -> dict:
    """Responde (rascunho ou envio) ao e-mail que trouxe cada ZIP incompleto. Um aviso por ZIP."""
    mode = reply_mode(mode)
    ensure_table(conn)
    found = find_hourly_gaps(conn, today=today, lookback_days=lookback_days)
    new_gaps = [g for g in found["gaps"] if not _already_notified(conn, g["filename"])]
    result = {
        "mode": mode,
        "gaps_total": len(found["gaps"]),
        "gaps_new": len(new_gaps),
        "pending_zip": len(found["pending"]),
        "on_disk_not_imported": [g["filename"] for g in found["not_imported"]],
        "replies": [],
    }
    if mode == "off" or not new_gaps:
        return result
    by_zip: dict[str, list[dict]] = {}
    for gap in new_gaps:
        by_zip.setdefault(gap["zip_name"], []).append(gap)
    for zip_name, items in sorted(by_zip.items()):
        outcome = worker({"zip_name": zip_name, "mode": mode, "body": compose_reply(zip_name, items)})
        entry = {"zip_name": zip_name, "files": [g["filename"] for g in items], **outcome}
        result["replies"].append(entry)
        if outcome.get("ok"):
            now = datetime.now().replace(microsecond=0).isoformat()
            conn.executemany(
                "INSERT OR REPLACE INTO hourly_gap_notices VALUES (?,?,?,?,?,?,?)",
                [(g["filename"], g["bank"], g["day"], g["hour"], zip_name, mode, now) for g in items],
            )
            conn.commit()
    return result
