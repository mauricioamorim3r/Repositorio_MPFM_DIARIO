"""Seção "Envelope operacional" do relatório mensal rápido.

Reaproveita as condições de contorno diárias (services.ops.boundary_conditions_service:
pressão/temperatura horárias do banco + GVF/WLR/velocidade/dP lidos no PI Vision)
e acrescenta a qualidade e os códigos de status do PI Vision, sem ler o consolidado Excel.
"""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from services.ops.boundary_conditions_service import (
    BOUNDARY_LIMITS,
    PI_TAG_TO_POINT,
    STATUS_NO_DATA,
    STATUS_OK,
    STATUS_OUT,
    STATUS_PARTIAL,
    STATUS_PI_MISSING,
    build_boundary_conditions,
    list_points,
)
from services.ops.pi_envelope_service import display_key

# Variáveis de status do PI Vision: o valor bruto (bitfield) não é interpretado aqui.
PI_STATUS_VARIABLES = (
    "Meter Status 1",
    "Meter Status 2",
    "Subsea meter Status",
    "PVT Error code",
    "PVT Warning",
    "Process Data Warn.",
    "Flow Calculation Warn.",
)
PI_RANGE_KEYS = (
    ("GVF", "GVF", "%"),
    ("WLR", "WLR", "%"),
    ("Velocity Mix", "Velocidade mistura", "m/s"),
    ("dP Inlet", "dP entrada", "mbar"),
    ("dP Outlet", "dP saída", "mbar"),
)
_PARAM_STATUS = (
    ("pressure", "Pressão"),
    ("temperature", "Temperatura"),
    ("gvf", "GVF"),
    ("wlr", "WLR"),
    ("velocity", "Velocidade"),
)


def _group_tags(groups: list[dict]) -> list[tuple[str, str]]:
    """(tag, papel) únicos na ordem dos grupos; papel = subsea/topside."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for group in groups:
        for role, key in (("subsea", "subsea_tag"), ("topside", "topside_tag")):
            tag = str(group.get(key) or "").strip()
            if tag and tag not in seen:
                seen.add(tag)
                out.append((tag, role))
    return out


def _pi_status(conn: sqlite3.Connection, first: str, last: str) -> dict[str, dict[str, Any]]:
    """Qualidade e códigos de status do PI Vision por ponto de medição."""
    rows = conn.execute(
        """
        SELECT day_ref, tag, variable_name, channel, group_name, value, quality
        FROM pi_vision_readings
        WHERE day_ref BETWEEN ? AND ?
        """,
        (first, last),
    ).fetchall()
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        point = PI_TAG_TO_POINT.get(str(row["tag"] or "").strip())
        if not point:
            continue
        entry = out.setdefault(point, {"readings": 0, "bad": 0, "days": set(), "bad_days": set(), "flags": defaultdict(Counter)})
        entry["readings"] += 1
        entry["days"].add(row["day_ref"])
        if str(row["quality"] or "").strip().upper() == "BAD":
            entry["bad"] += 1
            entry["bad_days"].add(row["day_ref"])
        variable = display_key(row["variable_name"], row["channel"], row["group_name"])
        value = row["value"]
        if variable in PI_STATUS_VARIABLES and value not in (None, 0, 0.0):
            entry["flags"][variable][f"{value:g}"] += 1
    result = {}
    for point, entry in out.items():
        result[point] = {
            "readings": entry["readings"],
            "bad": entry["bad"],
            "bad_pct": round(100.0 * entry["bad"] / entry["readings"], 1) if entry["readings"] else None,
            "days": len(entry["days"]),
            "bad_days": sorted(entry["bad_days"]),
            "flags": {var: dict(counter.most_common()) for var, counter in entry["flags"].items()},
        }
    return result


def _out_params(row: dict) -> list[str]:
    return [label for key, label in _PARAM_STATUS if row.get(f"status_{key}") == STATUS_OUT]


def build_envelope_section(conn: sqlite3.Connection, date_from: str, date_to: str, groups: list[dict]) -> dict[str, Any]:
    known = {point["tag"]: point for point in list_points()}
    wanted = _group_tags(groups)
    tags = [tag for tag, _ in wanted if tag in known]
    skipped = [tag for tag, _ in wanted if tag not in known]
    base: dict[str, Any] = {
        "date_from": date_from,
        "date_to": date_to,
        "limits": BOUNDARY_LIMITS,
        "skipped_tags": skipped,
        "points": [],
        "attention_rows": [],
        "pi_days": 0,
        "error": "",
    }
    if not tags:
        base["error"] = "Nenhum ponto do relatório possui cadastro de envelope."
        return base
    try:
        report = build_boundary_conditions(conn, date_from, date_to, tags)
    except ValueError as exc:
        base["error"] = str(exc)
        return base

    roles = dict(wanted)
    pi_status = _pi_status(conn, date_from, date_to)
    rows_by_tag: dict[str, list[dict]] = defaultdict(list)
    for row in report["rows"]:
        rows_by_tag[row["tag"]].append(row)

    points = []
    for summary in report["summary"]:
        own = rows_by_tag.get(summary["tag"], [])
        with_data = [r for r in own if r["hours_data"] > 0]
        pi_rows = [r for r in own if r["pi_collected"]]

        def avg(field: str):
            values = [r[field] for r in with_data if r[field] is not None]
            return round(mean(values), 3) if values else None

        pi_ranges = {}
        for key, _label, _unit in PI_RANGE_KEYS:
            values = [r["pi"].get(key) for r in pi_rows if r["pi"].get(key) is not None]
            pi_ranges[key] = {"min": min(values), "max": max(values)} if values else None
        param_out = Counter()
        for r in own:
            for label in _out_params(r):
                param_out[label] += 1
        status_counts = Counter(r["status"] for r in own)
        points.append({
            **summary,
            "role": roles.get(summary["tag"], ""),
            "pressure_avg": avg("pressure_avg"),
            "temperature_avg": avg("temperature_avg"),
            "pi_ranges": pi_ranges,
            "params_out": dict(param_out),
            "status_counts": dict(status_counts),
            "days_no_pi": sum(1 for r in with_data if r["status_gvf"] == STATUS_PI_MISSING),
            "pi_status": pi_status.get(summary["tag"]) or {},
        })

    attention = [
        {
            "day": r["day"], "tag": r["tag"], "label": r["label"], "status": r["status"],
            "params_out": _out_params(r), "hours_data": r["hours_data"],
            "pressure_max": r["pressure_max"], "temperature_max": r["temperature_max"],
            "gvf": r["pi"].get("GVF"), "wlr": r["pi"].get("WLR"), "velocity": r["pi"].get("Velocity Mix"),
            "pi_quality": r["pi_quality"], "mass_total_t": r["mass_total_corr_t"],
        }
        for r in report["rows"]
        if r["status"] in (STATUS_OUT, STATUS_PARTIAL)
    ]
    attention.sort(key=lambda item: (item["day"], item["tag"]))
    base.update(
        points=points,
        attention_rows=attention,
        pi_days=len({r["day"] for r in report["rows"] if r["pi_collected"]}),
    )
    base["summary"] = {
        "days_out_of_range": sum(p["days_out_of_range"] for p in points),
        "days_incomplete": sum(p["days_incomplete"] for p in points),
        "points": len(points),
    }
    return base


__all__ = ["build_envelope_section", "STATUS_OK", "STATUS_NO_DATA", "STATUS_OUT", "STATUS_PARTIAL"]
