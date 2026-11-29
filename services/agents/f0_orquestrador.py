"""
services/agents/f0_orquestrador.py
─────────────────────────────────────────────────────────────────────────────
Agente F0 — Orquestrador / Digest Diário (nível N1 para decisão, N3 apenas
para reexecutar agentes com falha transitória — o retry já é feito pelo
próprio agendador em `scheduler._run_daily_cycle`, que segue rodando os
demais agentes mesmo se um falhar).

Não dispara os outros agentes (isso é papel do agendador). Roda por último
no ciclo e consolida um digest único: quantos achados cada agente tem
abertos, quais são os mais antigos (candidatos a "esqueceram de mim") e
quais são os de severidade mais alta — para responder, em uma linha, "o que
precisa de mim agora".

Pergunta que responde: "Qual o resumo do dia e o que precisa de mim agora?"
"""

from __future__ import annotations

from datetime import datetime

from services.agents.agent_findings_service import list_findings, record_finding

ALL_AGENTS = ["A1", "A2", "A3", "B1", "B2", "B3", "C1", "C2", "C3", "C4", "C5", "D1", "D2", "D3", "E1", "E2", "F2", "F3"]
STALE_ESCALATION_DAYS = 14


def run(db_conn_factory) -> dict:
    conn = db_conn_factory()
    try:
        all_open = []
        for agent_code in ALL_AGENTS:
            all_open.extend(list_findings(conn, agent_code=agent_code, status="aberto", limit=200))

        now = datetime.now()
        by_agent: dict[str, int] = {}
        oldest: list[dict] = []
        for item in all_open:
            code = (item.get("payload") or {}).get("agent_code") or "?"
            by_agent[code] = by_agent.get(code, 0) + 1
            try:
                age_days = (now - datetime.fromisoformat(item["created_at"])).days
            except Exception:
                age_days = None
            oldest.append({"agent_code": code, "title": item.get("title"), "age_days": age_days, "severity": (item.get("payload") or {}).get("severity")})

        oldest = [o for o in oldest if o["age_days"] is not None]
        oldest.sort(key=lambda o: o["age_days"], reverse=True)
        stale_items = [o for o in oldest if o["age_days"] >= STALE_ESCALATION_DAYS]
        errors = [o for o in oldest if o["severity"] == "error"]

        lines = [f"{len(all_open)} achado(s) aberto(s) em {len(by_agent)} agente(s): " + ", ".join(f"{k}={v}" for k, v in sorted(by_agent.items()))]
        if errors:
            lines.append(f"{len(errors)} de severidade ERROR precisam de atenção imediata.")
        if stale_items:
            lines.append(f"{len(stale_items)} achado(s) abertos há {STALE_ESCALATION_DAYS}+ dias sem tratamento — candidatos a escalar.")
        digest_text = " ".join(lines) if lines else "Nenhum achado aberto em nenhum agente."

        finding = record_finding(
            conn,
            agent_code="F0",
            item_key="daily_digest",
            title=f"Digest diário: {len(all_open)} achado(s) aberto(s)",
            summary=digest_text,
            status="aberto" if all_open else "resolvido",
            severity="error" if errors else ("warn" if all_open else "info"),
            payload={
                "total_open": len(all_open),
                "by_agent": by_agent,
                "top_oldest": oldest[:10],
                "escalate": stale_items[:10],
            },
        )
    finally:
        conn.close()

    return {
        "agent_code": "F0",
        "total_open": len(all_open),
        "by_agent": by_agent,
        "escalate_count": len(stale_items),
        "digest_finding": finding,
    }
