"""
services/agents/e1_alarmes.py
─────────────────────────────────────────────────────────────────────────────
Agente E1 — Fila de Alarmes FCS/CV (nível N1: observa e prioriza).

Diferente de `/api/ai/agent/alarms` (que usa LLM para analisar um período
sob demanda), este agente é determinístico e roda em agenda: apenas conta e
prioriza os alarmes já abertos em `alarm_records`, sem chamar IA. Gera UM
achado consolidado por severidade (nunca um achado por alarme — nesta
instância há milhares de alarmes abertos, o que inviabilizaria uma linha por
alarme em methodology_flow_items).

Pergunta que responde: "Que alarme está aberto há mais tempo?"
"""

from __future__ import annotations

from services.agents.agent_findings_service import record_finding, resolve_finding

_TOP_N = 10


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    findings = []
    try:
        summary_rows = conn.execute(
            """
            SELECT severity_code, COUNT(*) AS n
            FROM alarm_records
            WHERE active=1 AND status_code NOT IN ('closed','cancelled')
            GROUP BY severity_code
            """
        ).fetchall()
        by_severity = {row["severity_code"]: row["n"] for row in summary_rows}
        critical_n = by_severity.get("critical", 0)

        max_date = conn.execute("SELECT MAX(production_date) FROM alarm_records").fetchone()[0]

        oldest_critical = conn.execute(
            """
            SELECT id, production_date, event_at, bank, tag, title
            FROM alarm_records
            WHERE active=1 AND status_code NOT IN ('closed','cancelled') AND severity_code='critical'
            ORDER BY production_date ASC, event_at ASC
            LIMIT ?
            """,
            (_TOP_N,),
        ).fetchall()

        item_key = "open_queue"
        if critical_n > 0:
            findings.append(
                record_finding(
                    conn,
                    agent_code="E1",
                    item_key=item_key,
                    title=f"{critical_n} alarme(s) crítico(s) aberto(s)",
                    summary=(
                        f"Fila aberta por severidade: {by_severity}. "
                        f"Dado mais recente em alarm_records: {max_date or 'n/d'}. "
                        f"Os {min(_TOP_N, len(oldest_critical))} mais antigos estão no payload."
                    ),
                    severity="error",
                    payload={
                        "by_severity": by_severity,
                        "max_production_date": max_date,
                        "oldest_critical": [dict(r) for r in oldest_critical],
                    },
                )
            )
        else:
            resolve_finding(conn, agent_code="E1", item_key=item_key)
    finally:
        conn.close()

    return {
        "agent_code": "E1",
        "by_severity": by_severity,
        "max_production_date": max_date,
        "open_findings": len(findings),
        "findings": findings,
    }
