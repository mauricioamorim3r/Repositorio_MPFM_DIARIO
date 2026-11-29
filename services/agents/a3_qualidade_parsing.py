"""
services/agents/a3_qualidade_parsing.py
─────────────────────────────────────────────────────────────────────────────
Agente A3 — Qualidade de Parsing / Ingestion QA (nível N1: observa e alerta;
N2 apenas na sugestão textual de invalidar cache, nunca aplicada sozinho).

Reaproveita `validation_issues` (já gravada pelo pipeline de importação em
cada execução) filtrando os tipos que indicam falha real de extração —
`pdf_rule_validation_failed`, `txt_rule_validation_failed` e
`duplicate_hourly` — na janela recente. Não decide invalidar cache nem trocar
PARSER_VERSION sozinho; apenas expõe a versão atual para contexto.

Pergunta que responde: "O parser extraiu certo nos últimos dias?"
"""

from __future__ import annotations

from datetime import datetime, timedelta

from services.agents.agent_findings_service import record_finding, resolve_finding

ISSUE_TYPES = ("pdf_rule_validation_failed", "txt_rule_validation_failed", "duplicate_hourly")
WINDOW_DAYS = 7
SEVERITY_BY_TYPE = {"pdf_rule_validation_failed": "error", "txt_rule_validation_failed": "error", "duplicate_hourly": "warn"}


def _current_parser_version() -> str:
    try:
        from mpfm_engine import PARSER_VERSION
        return PARSER_VERSION
    except Exception:
        return "desconhecida"


def run(db_conn_factory, *, window_days: int = WINDOW_DAYS) -> dict:
    date_from = (datetime.now().date() - timedelta(days=window_days)).isoformat()
    parser_version = _current_parser_version()

    conn = db_conn_factory()
    findings = []
    try:
        placeholders = ",".join("?" * len(ISSUE_TYPES))
        rows = conn.execute(
            f"""
            SELECT issue_type, ref_key, day_ref, COUNT(*) AS n, MAX(details) AS details, MAX(created_at) AS last_seen
            FROM validation_issues
            WHERE day_ref >= ? AND issue_type IN ({placeholders})
            GROUP BY issue_type, ref_key, day_ref
            ORDER BY day_ref DESC
            """,
            [date_from, *ISSUE_TYPES],
        ).fetchall()

        active_keys = set()
        for row in rows:
            item_key = f"{row['issue_type']}|{row['ref_key']}|{row['day_ref']}"
            active_keys.add(item_key)
            findings.append(
                record_finding(
                    conn,
                    agent_code="A3",
                    item_key=item_key,
                    title=f"Possível problema de extração ({row['issue_type']}): {row['ref_key']} em {row['day_ref']}",
                    summary=(
                        f"{row['n']} ocorrência(s) nos últimos {window_days} dias. "
                        f"Detalhe: {row['details']}. Última vez visto: {row['last_seen']}. "
                        f"Versão do parser em uso: {parser_version}."
                    ),
                    severity=SEVERITY_BY_TYPE.get(row["issue_type"], "warn"),
                    payload={
                        "issue_type": row["issue_type"],
                        "ref_key": row["ref_key"],
                        "day_ref": row["day_ref"],
                        "count": row["n"],
                        "parser_version": parser_version,
                    },
                )
            )

        open_rows = conn.execute(
            "SELECT item_key FROM methodology_flow_items WHERE active=1 AND scope='agent:A3' AND status='aberto'"
        ).fetchall()
        for row in open_rows:
            stored_key = row["item_key"][len("A3|"):]
            if stored_key not in active_keys:
                resolve_finding(conn, agent_code="A3", item_key=stored_key)
    finally:
        conn.close()

    return {
        "agent_code": "A3",
        "window_days": window_days,
        "parser_version": parser_version,
        "open_findings": len(findings),
        "findings": findings,
    }
