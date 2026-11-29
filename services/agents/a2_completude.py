"""
services/agents/a2_completude.py
─────────────────────────────────────────────────────────────────────────────
Agente A2 — Completude Horária/Diária (nível N1: observa e alerta).

Confirma, para um dia de referência, que cada banco tem 24 horas distintas
em measurements_curated (row_kind='hourly'). Não decide sozinho se o dia
"fecha" oficialmente — apenas expõe a matriz dia x banco x hora e aponta os
gaps, para o agente F1 (Auditor) e o C5 (Prazos) consumirem.

Pergunta que responde: "O dia fechou 24h x 6 bancos?"
"""

from __future__ import annotations

from datetime import datetime, timedelta

from services.agents.agent_findings_service import list_open_item_keys, record_finding, resolve_finding
from services.agents.a1_vigia_arquivos import EXPECTED_BANKS


def _hours_by_bank(conn, day_ref: str) -> dict[str, list[int]]:
    rows = conn.execute(
        """
        SELECT bank, hour_ref
        FROM measurements_curated
        WHERE day_ref = ? AND row_kind = 'hourly' AND bank IN ({})
        GROUP BY bank, hour_ref
        """.format(",".join("?" * len(EXPECTED_BANKS))),
        [day_ref, *EXPECTED_BANKS],
    ).fetchall()
    out: dict[str, list[int]] = {bank: [] for bank in EXPECTED_BANKS}
    for row in rows:
        if row["hour_ref"] is not None:
            out.setdefault(row["bank"], []).append(int(row["hour_ref"]))
    return out


def run(db_conn_factory, *, day_ref: str = "") -> dict:
    """`db_conn_factory` é uma função zero-arg que devolve uma conexão nova
    (mesmo padrão de `ctx["db_conn"]` usado em todo o app)."""
    target_day = day_ref or (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    conn = db_conn_factory()
    try:
        hours_by_bank = _hours_by_bank(conn, target_day)

        findings = []
        matrix = {}
        for bank in EXPECTED_BANKS:
            hours_present = sorted(set(hours_by_bank.get(bank, [])))
            missing_hours = sorted(set(range(24)) - set(hours_present))
            matrix[bank] = {"hours_present": len(hours_present), "missing_hours": missing_hours}
            item_key = f"{target_day}|{bank}"
            if missing_hours:
                result = record_finding(
                    conn,
                    agent_code="A2",
                    item_key=item_key,
                    title=f"{bank} incompleto em {target_day}: {len(missing_hours)} hora(s) faltando",
                    summary=(
                        f"Banco {bank} tem {len(hours_present)}/24 horas em measurements_curated "
                        f"para {target_day}. Horas ausentes: {', '.join(f'{h:02d}' for h in missing_hours)}."
                    ),
                    severity="error" if len(missing_hours) > 6 else "warn",
                    payload={"day_ref": target_day, "bank": bank, "missing_hours": missing_hours},
                )
                findings.append(result)
            else:
                resolve_finding(conn, agent_code="A2", item_key=item_key)

        resolved_previous = []
        hours_by_day: dict[str, dict[str, list[int]]] = {}
        for item_key in list_open_item_keys(conn, agent_code="A2"):
            parts = item_key.split("|")
            if len(parts) != 2 or parts[0] == target_day:
                continue
            day, bank = parts
            if day not in hours_by_day:
                hours_by_day[day] = _hours_by_bank(conn, day)
            if set(range(24)).issubset(set(hours_by_day[day].get(bank, []))):
                resolve_finding(conn, agent_code="A2", item_key=item_key)
                resolved_previous.append(item_key)

        return {
            "agent_code": "A2",
            "day_ref": target_day,
            "matrix": matrix,
            "open_findings": len(findings),
            "findings": findings,
            "resolved_previous": resolved_previous,
        }
    finally:
        conn.close()
