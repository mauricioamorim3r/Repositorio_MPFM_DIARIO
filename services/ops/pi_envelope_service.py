from __future__ import annotations

import re
import sqlite3
from collections import Counter


ENVELOPE_VARIABLES = (
    "Oil Rate m3/h",
    "Oil Rate t/h",
    "Gas Rate m3/h",
    "Gas Rate t/h",
    "Water Rate m3/h",
    "Water Rate t/h",
    "WLR",
    "WVF",
    "GVF",
    "GOR",
    "Temperature",
    "Pressure",
    "Density Mixture",
    "Density Gamma",
    "dP Inlet",
    "dP Outlet",
    "Velocity Mix",
    "Velocity Liquid",
    "Velocity Gas",
    "Water Conductivity",
    "Water Conductivity Input",
    "Stream Status",
    "PVT Error code",
    "Subsea meter Status",
    "Meter Status 1",
    "Meter Status 2",
    "Process Data Warn.",
    "Flow Calculation Warn.",
    "PVT Warning",
    "Continuous Phase Oil",
    "Continuous Phase Water",
    "Calculation Mode Multiphase",
    "Calculation Mode Wet Gas",
    "Calculation Mode Auto Switch",
    "Live PVT",
    "Water Conductivity Input Mode",
    "Water Density Input Mode",
)
_MODE_INPUT_VARIABLES = {"Water Conductivity Input", "Water Density Input"}


def display_key(variable: str, channel: str, group: str) -> str:
    """Coluna da visão diária: separa canais (Mix/Liq/Gas, Mixture/Gamma, ...)
    sem misturar o modo 0/1 de 'Calculation Modes' com o valor em mS/cm."""
    variable = str(variable or "").strip()
    channel = str(channel or "").strip()
    if group == "Calculation Modes" and variable in _MODE_INPUT_VARIABLES and not channel:
        return f"{variable} Mode"
    if not channel or channel == "Used" or (variable == "Water Conductivity Input" and channel == "Input"):
        return variable
    return f"{variable} {channel}"

_QUALITY_RANK = {
    "GOOD": 0,
    "UNKNOWN": 1,
    "UNCERTAIN": 2,
    "BAD": 3,
    "ERROR": 4,
}


def _quality_key(value: object) -> tuple[int, str]:
    text = str(value or "Unknown").strip() or "Unknown"
    return _QUALITY_RANK.get(text.upper(), 1), text


def _validate_month(month: str) -> str:
    value = str(month or "").strip()
    if value and not re.fullmatch(r"\d{4}-\d{2}", value):
        raise ValueError("Mês inválido. Use o formato YYYY-MM.")
    return value


def list_pi_envelope_readings(
    db_conn: sqlite3.Connection,
    *,
    month: str = "",
    tag: str = "",
    quality: str = "",
) -> dict:
    month = _validate_month(month)
    clauses = ["1=1"]
    params: list[str] = []
    if month:
        clauses.append("day_ref BETWEEN ? AND ?")
        params.extend((f"{month}-01", f"{month}-31"))
    if tag:
        clauses.append("tag=?")
        params.append(str(tag).strip())
    if quality:
        clauses.append("UPPER(quality)=UPPER(?)")
        params.append(str(quality).strip())

    rows = db_conn.execute(
        f"""
        SELECT
            day_ref, tag, variable_name, channel, group_name, timestamp,
            value, value_text, quality, source_file
        FROM pi_vision_readings
        WHERE {' AND '.join(clauses)}
        ORDER BY day_ref DESC, tag, variable_name, channel
        """,
        params,
    ).fetchall()

    readings = []
    daily: dict[tuple[str, str], dict] = {}
    quality_counts: Counter[str] = Counter()
    tags: set[str] = set()
    variables: set[str] = set()

    for raw in rows:
        row = dict(raw)
        row_quality = str(row.get("quality") or "Unknown").strip() or "Unknown"
        value = row.get("value")
        value_text = row.get("value_text")
        display_value = value if value is not None else value_text
        item = {
            "day": str(row.get("day_ref") or ""),
            "tag": str(row.get("tag") or ""),
            "variable": str(row.get("variable_name") or ""),
            "channel": str(row.get("channel") or ""),
            "group": str(row.get("group_name") or ""),
            "timestamp": str(row.get("timestamp") or ""),
            "value": value,
            "value_text": value_text,
            "display_value": display_value,
            "quality": row_quality,
            "source_file": str(row.get("source_file") or ""),
        }
        readings.append(item)
        quality_counts[row_quality] += 1
        tags.add(item["tag"])
        column = display_key(item["variable"], item["channel"], item["group"])
        variables.add(column)

        key = (item["day"], item["tag"])
        daily_row = daily.setdefault(
            key,
            {
                "day": item["day"],
                "tag": item["tag"],
                "quality": "Good",
                "values": {},
                "source_files": [],
            },
        )
        existing_cell = daily_row["values"].get(column)
        if existing_cell is None or _quality_key(row_quality) > _quality_key(existing_cell["quality"]):
            daily_row["values"][column] = {
                "value": value,
                "value_text": value_text,
                "display_value": display_value,
                "quality": row_quality,
                "channel": item["channel"],
                "group": item["group"],
            }
        if _quality_key(row_quality) > _quality_key(daily_row["quality"]):
            daily_row["quality"] = row_quality
        if item["source_file"] and item["source_file"] not in daily_row["source_files"]:
            daily_row["source_files"].append(item["source_file"])

    daily_rows = sorted(daily.values(), key=lambda item: (item["day"], item["tag"]), reverse=True)
    available_months = [
        row[0]
        for row in db_conn.execute(
            """
            SELECT DISTINCT substr(day_ref,1,7)
            FROM pi_vision_readings
            WHERE day_ref<>''
            ORDER BY 1 DESC
            """
        ).fetchall()
        if row[0]
    ]
    return {
        "month": month,
        "tags": sorted(tags),
        "variables": [name for name in ENVELOPE_VARIABLES if name in variables]
        + sorted(variables - set(ENVELOPE_VARIABLES)),
        "available_months": available_months,
        "quality_counts": dict(sorted(quality_counts.items())),
        "total_readings": len(readings),
        "total_daily_rows": len(daily_rows),
        "date_range": {
            "from": min((item["day"] for item in readings), default=""),
            "to": max((item["day"] for item in readings), default=""),
        },
        "daily_rows": daily_rows,
        "readings": readings,
    }
