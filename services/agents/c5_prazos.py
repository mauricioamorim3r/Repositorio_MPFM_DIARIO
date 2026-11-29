"""
services/agents/c5_prazos.py
─────────────────────────────────────────────────────────────────────────────
Agente C5 — Prazos e Cronograma Regulatório (nível N1: observa e organiza,
não executa). É o "painel de comando" alimentado por B3/C2/C4 e consumido
pelo F1 (Auditor) e F0 (Orquestrador).

Reaproveita deadline_items (mesma tabela por trás de GET /api/deadlines) e
replica localmente o pequeno cálculo de status/dias restantes já usado em
server.py (`_deadline_payload`) para não depender de importar o módulo
`server` (evitaria import circular, já que server.py é quem registra os
agentes).

Pergunta que responde: "O que vence essa semana e quem é o responsável?"
"""

from __future__ import annotations

from datetime import datetime

from repositories.cards import CardsRepository
from services.agents.agent_findings_service import record_finding, resolve_finding

URGENT_WINDOW_DAYS = 7


def _parse_date(value: str):
    return datetime.strptime(value, "%Y-%m-%d")


def _status_and_days_remaining(row: dict, today: str) -> tuple[str, int | None]:
    due = str(row.get("due_date") or "").strip()
    completion_date = str(row.get("completion_date") or "").strip()
    source_status = str(row.get("source_status") or "").upper()
    if not due:
        return "Sem data", None
    days_remaining = (_parse_date(due) - _parse_date(today)).days
    status = "Atrasado" if days_remaining < 0 else "Hoje" if days_remaining == 0 else "Em dia"
    is_closed = bool(completion_date) or any(term in source_status for term in ("CONCLU", "ENVIADO", "EVIDÊNCIA"))
    if is_closed:
        status = "Concluído com atraso" if (completion_date and _parse_date(completion_date) > _parse_date(due)) else "Concluído"
    return status, days_remaining


def run(db_conn_factory) -> dict:
    today = datetime.now().strftime("%Y-%m-%d")
    repo = CardsRepository(db_conn_factory)
    rows = [dict(r) for r in repo.list_deadlines(active_only=1)]

    agenda = []
    for row in rows:
        status, days_remaining = _status_and_days_remaining(row, today)
        if status in ("Concluído", "Concluído com atraso"):
            continue
        agenda.append({**row, "status": status, "days_remaining": days_remaining})

    # Prioriza: atrasado primeiro, depois por proximidade da data, depois por risk_level.
    risk_rank = {"alto": 0, "high": 0, "médio": 1, "medio": 1, "medium": 1, "baixo": 2, "low": 2}

    def sort_key(item):
        days = item["days_remaining"]
        overdue_rank = 0 if item["status"] == "Atrasado" else 1
        days_rank = days if days is not None else 9999
        risk = risk_rank.get(str(item.get("risk_level") or "").strip().lower(), 3)
        return (overdue_rank, days_rank, risk)

    agenda.sort(key=sort_key)

    conn = db_conn_factory()
    findings = []
    try:
        urgent_keys = set()
        for item in agenda:
            days = item["days_remaining"]
            if item["status"] != "Atrasado" and (days is None or days > URGENT_WINDOW_DAYS):
                continue
            item_key = f"deadline:{item['id']}"
            urgent_keys.add(item_key)
            severity = "error" if item["status"] == "Atrasado" else "warn"
            title = f"{item['status']}: {item['subject']}"
            summary = (
                f"Categoria: {item.get('category') or 'n/d'} | Vencimento: {item.get('due_date') or 'sem data'} | "
                f"Responsável: {item.get('responsible_area') or 'não definido'} | "
                f"Ação recomendada: {item.get('recommended_action') or 'não definida'}."
            )
            findings.append(
                record_finding(
                    conn,
                    agent_code="C5",
                    item_key=item_key,
                    title=title,
                    summary=summary,
                    severity=severity,
                    payload={
                        "deadline_id": item["id"],
                        "subject": item.get("subject"),
                        "due_date": item.get("due_date"),
                        "days_remaining": days,
                        "responsible_area": item.get("responsible_area"),
                        "risk_level": item.get("risk_level"),
                    },
                )
            )
        open_rows = conn.execute(
            "SELECT item_key FROM methodology_flow_items WHERE active=1 AND scope='agent:C5' AND status='aberto'"
        ).fetchall()
        for row in open_rows:
            stored_key = row["item_key"][len("C5|"):]
            if stored_key not in urgent_keys:
                resolve_finding(conn, agent_code="C5", item_key=stored_key)
    finally:
        conn.close()

    return {
        "agent_code": "C5",
        "today": today,
        "agenda_size": len(agenda),
        "urgent_count": len(findings),
        "top_agenda": agenda[:15],
        "findings": findings,
    }
