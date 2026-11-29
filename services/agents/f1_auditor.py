"""
services/agents/f1_auditor.py
─────────────────────────────────────────────────────────────────────────────
Agente F1 — Auditor de Conformidade (nível N1: só prova o gap e escala,
nunca resolve sozinho).

Não acessa arquivo bruto nem tabelas operacionais diretamente — lê apenas os
achados já gravados pelos demais agentes (A1, A2, C1, C5, ...) via
agent_findings_service.list_findings e monta um único relatório "Gaps de
Conformidade", ordenado por severidade.

Pergunta que responde: "Existe algum gap de regulação/ANP hoje?"
"""

from __future__ import annotations

from services.agents.agent_findings_service import list_findings, record_finding

SOURCE_AGENTS = ["A1", "A2", "B1", "B3", "C1", "C2", "C4", "C5"]
SEVERITY_RANK = {"error": 0, "warn": 1, "info": 2}


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    try:
        all_open = []
        for agent_code in SOURCE_AGENTS:
            all_open.extend(list_findings(conn, agent_code=agent_code, status="aberto", limit=200))

        all_open.sort(key=lambda item: SEVERITY_RANK.get(item.get("payload", {}).get("severity", "info"), 2))

        by_agent = {}
        for item in all_open:
            code = item.get("payload", {}).get("agent_code") or "?"
            by_agent.setdefault(code, []).append(item)

        summary_lines = [f"{code}: {len(items)} gap(s) aberto(s)" for code, items in sorted(by_agent.items())]
        title = (
            f"Nenhum gap de conformidade aberto ({len(all_open)})"
            if not all_open
            else f"{len(all_open)} gap(s) de conformidade aberto(s)"
        )
        summary = " | ".join(summary_lines) if summary_lines else "Todos os agentes de vigilância estão limpos."

        result = record_finding(
            conn,
            agent_code="F1",
            item_key="gaps_conformidade",
            title=title,
            summary=summary,
            status="aberto" if all_open else "resolvido",
            severity="error" if any(i.get("payload", {}).get("severity") == "error" for i in all_open) else (
                "warn" if all_open else "info"
            ),
            payload={
                "total_open": len(all_open),
                "by_agent": {code: len(items) for code, items in by_agent.items()},
                "top_items": [
                    {"agent_code": i.get("payload", {}).get("agent_code"), "title": i.get("title"), "severity": i.get("payload", {}).get("severity")}
                    for i in all_open[:20]
                ],
            },
        )

        return {
            "agent_code": "F1",
            "total_open": len(all_open),
            "by_agent": {code: len(items) for code, items in by_agent.items()},
            "digest_finding": result,
        }
    finally:
        conn.close()
