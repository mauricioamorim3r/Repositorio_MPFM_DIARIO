"""
services/agents/b2_cv_criterios.py
─────────────────────────────────────────────────────────────────────────────
Agente B2 — Critérios, CV (Computador de Vazão) e Incerteza (nível N1:
observa e alerta).

Reaproveita `painel_operador_cv_config_snapshots` (mesma tabela usada por
`/api/painel-operador/technical-monitor`) comparando snapshots consecutivos
por (flow_computer, tag, parameter_name) para detectar mudança de valor —
sem recalcular incerteza (a tabela `sgmfm_analise_pvt`, que seria a base para
isso, está vazia nesta instância). Não decide se a mudança é "aprovada"; só
sinaliza para revisão humana.

Nota de dado: nesta sessão, os snapshots cobrem apenas 2026-06-01 a
2026-06-02 — o agente sinaliza isso como `stale_snapshot`, no mesmo padrão
já usado por B1.

Pergunta que responde: "Mudou algum parâmetro do CV sem explicação?"
"""

from __future__ import annotations

from datetime import datetime

from services.agents.agent_findings_service import record_finding

STALE_AFTER_DAYS = 30


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    findings = []
    changes = []
    newest_date = None
    try:
        row = conn.execute(
            "SELECT MAX(production_date) FROM painel_operador_cv_config_snapshots WHERE production_date<>''"
        ).fetchone()
        newest_date = row[0] if row else None

        rows = conn.execute(
            """
            SELECT production_date, flow_computer, tag, parameter_name, parameter_value
            FROM painel_operador_cv_config_snapshots
            WHERE production_date<>'' AND parameter_name<>''
            ORDER BY flow_computer, tag, parameter_name, production_date
            """
        ).fetchall()

        previous_by_key: dict[tuple, object] = {}
        for r in rows:
            key = (r["flow_computer"] or "", r["tag"] or "", r["parameter_name"] or "")
            previous = previous_by_key.get(key)
            if previous is not None and str(previous["parameter_value"] or "") != str(r["parameter_value"] or ""):
                changes.append(
                    {
                        "flow_computer": r["flow_computer"],
                        "tag": r["tag"],
                        "parameter_name": r["parameter_name"],
                        "previous_value": previous["parameter_value"],
                        "current_value": r["parameter_value"],
                        "previous_date": previous["production_date"],
                        "current_date": r["production_date"],
                    }
                )
            previous_by_key[key] = r

        for change in changes:
            item_key = f"{change['flow_computer']}|{change['tag']}|{change['parameter_name']}|{change['current_date']}"
            findings.append(
                record_finding(
                    conn,
                    agent_code="B2",
                    item_key=item_key,
                    title=f"Parâmetro CV alterado: {change['parameter_name']} em {change['tag']} ({change['flow_computer']})",
                    summary=(
                        f"De {change['previous_value']} ({change['previous_date']}) para "
                        f"{change['current_value']} ({change['current_date']})."
                    ),
                    severity="warn",
                    payload=change,
                )
            )

        if newest_date:
            age_days = (datetime.now().date() - datetime.strptime(newest_date, "%Y-%m-%d").date()).days
            if age_days > STALE_AFTER_DAYS:
                findings.append(
                    record_finding(
                        conn,
                        agent_code="B2",
                        item_key="stale_snapshot",
                        title=f"Dados de configuração CV desatualizados ({age_days} dias)",
                        summary=(
                            f"Última data em painel_operador_cv_config_snapshots é {newest_date}, "
                            f"{age_days} dias atrás. Mudanças recentes de CV podem não estar visíveis aqui."
                        ),
                        severity="info",
                        payload={"newest_date": newest_date, "age_days": age_days},
                    )
                )
    finally:
        conn.close()

    return {
        "agent_code": "B2",
        "newest_snapshot_date": newest_date,
        "changes_detected": len(changes),
        "open_findings": len(findings),
        "findings": findings,
    }
