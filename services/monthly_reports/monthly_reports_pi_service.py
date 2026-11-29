"""Preparação do relatório mensal: coleta no PI Vision os dias do período que ainda não têm leituras.

Reaproveita o executor de coleta em janela (services.ops.boundary_conditions_service), que roda em
segundo plano, informa o progresso por dia e pula dias já coletados.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any, Callable

from services.ops import boundary_conditions_service as bcs


def missing_pi_days(conn: sqlite3.Connection, date_from: str, date_to: str, today: date | None = None) -> list[str]:
    """Dias do período (até ontem) sem nenhuma leitura PI Vision. O dia corrente ainda está em curso."""
    start = date.fromisoformat(date_from)
    end = min(date.fromisoformat(date_to), (today or date.today()) - timedelta(days=1))
    if end < start:
        return []
    have = {
        row[0]
        for row in conn.execute(
            "SELECT DISTINCT day_ref FROM pi_vision_readings WHERE day_ref BETWEEN ? AND ?",
            (start.isoformat(), end.isoformat()),
        )
    }
    days = []
    current = start
    while current <= end:
        if current.isoformat() not in have:
            days.append(current.isoformat())
        current += timedelta(days=1)
    return days


def prepare_pi_collection(
    conn_factory: Callable[[], sqlite3.Connection],
    date_from: str,
    date_to: str,
    *,
    today: date | None = None,
    start_job: Callable[..., dict[str, Any]] | None = None,
    get_job: Callable[[], dict[str, Any] | None] | None = None,
) -> dict[str, Any]:
    """Inicia a coleta dos dias faltantes (se houver) e descreve o que foi feito."""
    start_job = start_job or bcs.start_collection_job
    get_job = get_job or bcs.get_collection_job
    conn = conn_factory()
    try:
        missing = missing_pi_days(conn, date_from, date_to, today)
    finally:
        conn.close()

    result: dict[str, Any] = {
        "date_from": date_from,
        "date_to": date_to,
        "missing_days": missing,
        "needs_collection": bool(missing),
        "busy": False,
        "clipped": False,
        "message": "",
        "job": None,
    }
    if not missing:
        return result

    window_to = date.fromisoformat(missing[-1])
    window_from = date.fromisoformat(missing[0])
    if (window_to - window_from).days + 1 > bcs.MAX_COLLECTION_DAYS:
        window_from = window_to - timedelta(days=bcs.MAX_COLLECTION_DAYS - 1)
        result["clipped"] = True
        result["message"] = f"Período longo: a coleta automática cobre apenas os últimos {bcs.MAX_COLLECTION_DAYS} dias faltantes."
    try:
        result["job"] = start_job(
            window_from.isoformat(),
            window_to.isoformat(),
            force=False,
            conn_factory=conn_factory,
            today=today,
        )
    except RuntimeError as exc:
        # Já existe uma coleta em janela em andamento: o chamador passa a acompanhá-la.
        result["busy"] = True
        result["message"] = str(exc)
        result["job"] = get_job()
    return result
