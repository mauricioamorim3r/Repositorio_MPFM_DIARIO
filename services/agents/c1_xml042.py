"""
services/agents/c1_xml042.py
─────────────────────────────────────────────────────────────────────────────
Agente C1 — XML 042 (Geração, Aprovação, Rastreio ANP), nível N2: sugere e
prepara, nunca aprova sozinho.

Reaproveita services.xml042.list_xml042_candidates (a mesma função por trás
de GET /api/xml042/candidates) para achar poços elegíveis sem XML 042 do mês
e, principalmente, poços produzindo sem cadastro ANP ("sem cadastro" /
catalog_missing) — o gap que motivou este guia de agentes (caso PE_EO105).

Cada poço sem cadastro vira uma proposta N2 em ai_action_requests, visível em
GET /api/ai/actions?status=pending, para um humano decidir se cadastra o poço
ou se a ausência é esperada (poço desligado, por exemplo).

Pergunta que responde: "Todo poço elegível tem XML 042 tipo M do mês gerado?"
"""

from __future__ import annotations

from datetime import datetime

from repositories.xml042 import Xml042Repository
from services.xml042 import list_xml042_candidates
from services.agents.agent_findings_service import propose_action, record_finding, resolve_finding


def run(db_conn_factory, normalize_tag_name, *, month: str = "") -> dict:
    target_month = month or datetime.now().strftime("%Y-%m")
    repo = Xml042Repository(db_conn_factory, normalize_tag_name)
    payload = list_xml042_candidates(
        repo,
        month=target_month,
        normalize_tag_name=normalize_tag_name,
    )
    rows = payload.get("rows") or []

    missing_by_well: dict[str, dict] = {}
    for row in rows:
        if row.get("catalog_match_status") != "sem cadastro":
            continue
        key = f"{row.get('well_operator_name')}|{row.get('subsea_tag')}"
        entry = missing_by_well.setdefault(
            key,
            {
                "well_operator_name": row.get("well_operator_name"),
                "subsea_tag": row.get("subsea_tag"),
                "bank": row.get("bank"),
                "days": [],
            },
        )
        entry["days"].append(row.get("production_day"))

    conn = db_conn_factory()
    findings = []
    proposals = []
    try:
        for key, entry in missing_by_well.items():
            item_key = f"{target_month}|{key}"
            n_days = len(entry["days"])
            title = f"Poço sem cadastro ANP: {entry['well_operator_name']} ({entry['subsea_tag']})"
            summary = (
                f"Produzindo em {entry['bank']} sem registro em well_catalog_042 há {n_days} dia(s) "
                f"no mês {target_month} (dias: {', '.join(sorted(entry['days']))}). "
                "Sem XML 042 tipo M, este poço não está sendo reportado à ANP."
            )
            finding = record_finding(
                conn,
                agent_code="C1",
                item_key=item_key,
                title=title,
                summary=summary,
                severity="error" if n_days >= 5 else "warn",
                payload={"month": target_month, **entry},
            )
            findings.append(finding)

            proposal = propose_action(
                conn,
                agent_code="C1",
                action_type="abrir_pendencia",
                target_area="pendencia",
                title=title,
                summary=summary + " Ação sugerida: cadastrar o poço em well_catalog_042 ou confirmar que está fora de operação.",
                payload={"month": target_month, **entry},
            )
            proposals.append(proposal)

        # Resolve achados de meses/poços que passaram a ter cadastro.
        active_keys = {f"{target_month}|{key}" for key in missing_by_well}
        open_rows = conn.execute(
            """
            SELECT item_key FROM methodology_flow_items
            WHERE active=1 AND scope='agent:C1' AND status='aberto' AND item_key LIKE ?
            """,
            (f"C1|{target_month}|%",),
        ).fetchall()
        for row in open_rows:
            stored_key = row["item_key"][len("C1|"):]
            if stored_key not in active_keys:
                resolve_finding(conn, agent_code="C1", item_key=stored_key)
    finally:
        conn.close()

    return {
        "agent_code": "C1",
        "month": target_month,
        "candidates_checked": len(rows),
        "wells_without_catalog": len(missing_by_well),
        "findings": findings,
        "proposals": proposals,
    }
