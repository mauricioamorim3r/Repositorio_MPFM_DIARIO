"""
services/agents/e2_checklist_diario.py
─────────────────────────────────────────────────────────────────────────────
Agente E2 — Checklist Diário / Painel do Operador (nível N1: observa e
alerta).

Confirma que o checklist diário (`painel_operador_daily_checklist_runs`,
importado a partir do arquivo .xlsm "Bacalhau - Checklist Diario_*") foi
importado recentemente. Não valida linha a linha (`_rows`); o volume dessa
tabela (dezenas de milhares de linhas) não se presta a um achado por linha —
o sinal N1 útil aqui é "a importação do checklist está em dia?".

Pergunta que responde: "O checklist do turno foi concluído/importado?"
"""

from __future__ import annotations

from datetime import datetime

from services.agents.agent_findings_service import record_finding, resolve_finding

STALE_AFTER_DAYS = 14


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    findings = []
    try:
        row = conn.execute(
            "SELECT source_file, imported_at, status, row_count FROM painel_operador_daily_checklist_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()

        item_key = "last_import"
        if row is None:
            findings.append(
                record_finding(
                    conn,
                    agent_code="E2",
                    item_key=item_key,
                    title="Nenhuma importação de checklist diário encontrada",
                    summary="Tabela painel_operador_daily_checklist_runs está vazia.",
                    severity="warn",
                    payload={},
                )
            )
            return {"agent_code": "E2", "last_import": None, "open_findings": len(findings), "findings": findings}

        imported_at = str(row["imported_at"] or "")
        age_days = None
        try:
            age_days = (datetime.now() - datetime.fromisoformat(imported_at)).days
        except Exception:
            pass

        if age_days is not None and age_days > STALE_AFTER_DAYS:
            findings.append(
                record_finding(
                    conn,
                    agent_code="E2",
                    item_key=item_key,
                    title=f"Checklist diário não importado há {age_days} dias",
                    summary=(
                        f"Última importação: {imported_at}, arquivo {row['source_file']}, "
                        f"status={row['status']}, {row['row_count']} linha(s)."
                    ),
                    severity="warn",
                    payload={"imported_at": imported_at, "age_days": age_days, "source_file": row["source_file"]},
                )
            )
        else:
            resolve_finding(conn, agent_code="E2", item_key=item_key)
    finally:
        conn.close()

    return {
        "agent_code": "E2",
        "last_import_at": imported_at,
        "age_days": age_days,
        "open_findings": len(findings),
        "findings": findings,
    }
