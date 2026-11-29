"""
services/agents/c3_sgmfm.py
─────────────────────────────────────────────────────────────────────────────
Agente C3 — SGM-FM: Rotina Diária e Logbook (nível N1: observa e alerta).

Verifica se `sgmfm_rotina_diaria` e `sgmfm_logbook` (colunas `base_date` e
`reference_date`, respectivamente) têm registro para os dias recentes.

Nota honesta de dado: nesta instância, `sgmfm_rotina_diaria` tem apenas 1
linha no total e `sgmfm_logbook` tem 0 — sinal de que a funcionalidade pode
ainda não estar em uso operacional real, não necessariamente uma
não-conformidade. Por isso os achados aqui usam severidade `info`, não
`error`/`warn` como os demais agentes — cabe a um humano confirmar se é gap
real ou funcionalidade não adotada antes de escalar.

Pergunta que responde: "A rotina/logbook diária foi preenchida?"
"""

from __future__ import annotations

from datetime import datetime, timedelta

from services.agents.agent_findings_service import record_finding, resolve_finding

WINDOW_DAYS = 7


def _iter_days(window_days: int) -> list[str]:
    today = datetime.now().date()
    return [(today - timedelta(days=i)).isoformat() for i in range(1, window_days + 1)]


def run(db_conn_factory, *, window_days: int = WINDOW_DAYS) -> dict:
    days = _iter_days(window_days)
    conn = db_conn_factory()
    findings = []
    try:
        rotina_days = {
            r[0] for r in conn.execute("SELECT DISTINCT base_date FROM sgmfm_rotina_diaria WHERE active=1").fetchall()
        }
        logbook_days = {
            r[0] for r in conn.execute("SELECT DISTINCT reference_date FROM sgmfm_logbook WHERE active=1").fetchall()
        }

        missing_rotina = [d for d in days if d not in rotina_days]
        missing_logbook = [d for d in days if d not in logbook_days]

        if missing_rotina:
            findings.append(
                record_finding(
                    conn,
                    agent_code="C3",
                    item_key="rotina_diaria",
                    title=f"Rotina diária SGM-FM sem preenchimento em {len(missing_rotina)}/{window_days} dia(s) recentes",
                    summary=(
                        f"Dias sem registro em sgmfm_rotina_diaria: {', '.join(sorted(missing_rotina))}. "
                        "Confirmar com o time se a rotina diária está sendo usada operacionalmente."
                    ),
                    severity="info",
                    payload={"missing_days": missing_rotina, "window_days": window_days},
                )
            )
        else:
            resolve_finding(conn, agent_code="C3", item_key="rotina_diaria")

        if missing_logbook:
            findings.append(
                record_finding(
                    conn,
                    agent_code="C3",
                    item_key="logbook",
                    title=f"Logbook SGM-FM sem preenchimento em {len(missing_logbook)}/{window_days} dia(s) recentes",
                    summary=(
                        f"Dias sem registro em sgmfm_logbook: {', '.join(sorted(missing_logbook))}. "
                        "Confirmar com o time se o logbook está sendo usado operacionalmente."
                    ),
                    severity="info",
                    payload={"missing_days": missing_logbook, "window_days": window_days},
                )
            )
        else:
            resolve_finding(conn, agent_code="C3", item_key="logbook")
    finally:
        conn.close()

    return {
        "agent_code": "C3",
        "window_days": window_days,
        "missing_rotina_days": len(missing_rotina),
        "missing_logbook_days": len(missing_logbook),
        "open_findings": len(findings),
        "findings": findings,
    }
