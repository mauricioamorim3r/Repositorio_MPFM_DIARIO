"""
services/agents/d3_amostragem_qualidade.py
─────────────────────────────────────────────────────────────────────────────
Agente D3 — Amostragem e Qualidade (nível N1: observa e alerta).

Vigia o `status` já calculado em `painel_operador_quality_lab_samples`
(mesmo padrão de B1/B3/D2 — não recalcula desvio de BSW/densidade) e a
recência da última amostra. Não há tabela de "programação" de amostragem
nesta base — por isso o agente não afirma que uma amostra "foi perdida",
apenas que "não há amostra recente", uma diferença importante de escopo.

Pergunta que responde: "As amostras foram coletadas e batem com o PVT?"
(parcialmente: confirma coleta recente e status; não valida contra PVT)
"""

from __future__ import annotations

from datetime import datetime

from services.agents.agent_findings_service import record_finding, resolve_finding

STALE_AFTER_DAYS = 30
_RECENT_WINDOW_ROWS = 30


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    findings = []
    try:
        newest = conn.execute("SELECT MAX(sample_date) FROM painel_operador_quality_lab_samples").fetchone()[0]

        rows = conn.execute(
            """
            SELECT id, sample_date, status, bsw_percent, api_gravity
            FROM painel_operador_quality_lab_samples
            WHERE lower(COALESCE(status,'')) NOT IN ('ok','')
            ORDER BY sample_date DESC
            LIMIT ?
            """,
            (_RECENT_WINDOW_ROWS,),
        ).fetchall()

        if rows:
            worst = rows[0]
            findings.append(
                record_finding(
                    conn,
                    agent_code="D3",
                    item_key="attention",
                    title=f"{len(rows)} amostra(s) fora de 'ok' nas últimas {_RECENT_WINDOW_ROWS} linhas",
                    summary=(
                        f"Mais recente com atenção: {worst['sample_date']}, status={worst['status']}, "
                        f"BSW={worst['bsw_percent']}%, API={worst['api_gravity']}."
                    ),
                    severity="warn",
                    payload={"count": len(rows), "newest_flagged": dict(worst)},
                )
            )
        else:
            resolve_finding(conn, agent_code="D3", item_key="attention")

        if newest:
            try:
                age_days = (datetime.now().date() - datetime.strptime(newest, "%Y-%m-%d").date()).days
            except ValueError:
                age_days = None
            if age_days is not None and age_days > STALE_AFTER_DAYS:
                findings.append(
                    record_finding(
                        conn,
                        agent_code="D3",
                        item_key="stale",
                        title=f"Amostras de qualidade desatualizadas ({age_days} dias)",
                        summary=f"Última amostra em painel_operador_quality_lab_samples é de {newest}, {age_days} dias atrás.",
                        severity="info",
                        payload={"newest_date": newest, "age_days": age_days},
                    )
                )
            else:
                resolve_finding(conn, agent_code="D3", item_key="stale")
    finally:
        conn.close()

    return {"agent_code": "D3", "newest_sample_date": newest, "open_findings": len(findings), "findings": findings}
