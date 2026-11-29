"""
services/agents/b1_envelope_medicao.py
─────────────────────────────────────────────────────────────────────────────
Agente B1 — Envelope de Medição (nível N1: observa e alerta).

Decisão registrada em docs/agents/IMPLEMENTACAO_FASE1_2026-09-29.md: em vez
de recalcular "valor atual x faixa calibrada" a partir de measurements_curated
(o que exigiria inventar regras de normalização de unidade não confirmadas),
este agente **vigia o resultado já calculado** em
Painel_Operador/dashboard-anp-radar/src/data/dashboard-data.json (bloco
"limitMonitors", o mesmo consumido por GET /api/painel-operador/technical-monitor
e pela sincronização para painel_operador_measurement_limits). Não recalcula
nada; só observa e alerta quando o status já vem "warn"/"critical" da fonte.

Como esse arquivo é uma foto (não é recalculado a cada hora), o agente
também sinaliza quando a foto está desatualizada, para quem for tratar o
alerta saber se ele ainda reflete a realidade.

Pergunta que responde: "Algum poço/instrumento saiu da faixa calibrada,
segundo o último cálculo já feito pelo Painel do Operador?"
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from services.painel_operador.staging_service import PainelOperadorStagingService
from services.agents.agent_findings_service import record_finding, resolve_finding

STALE_AFTER_DAYS = 30
STATUS_SEVERITY = {"critical": "error", "warn": "warn", "ok": "info"}


def run(module_root: Path, db_conn_factory) -> dict:
    service = PainelOperadorStagingService(Path(module_root))
    try:
        result = service.data(["limitMonitors"])
    except FileNotFoundError as exc:
        conn = db_conn_factory()
        try:
            finding = record_finding(
                conn,
                agent_code="B1",
                item_key="source_missing",
                title="Dados de envelope de medição (limitMonitors) não encontrados",
                summary=str(exc),
                severity="warn",
                payload={"error": str(exc)},
            )
        finally:
            conn.close()
        return {"agent_code": "B1", "error": str(exc), "findings": [finding]}

    rows = (result.get("data") or {}).get("limitMonitors") or []
    source_path = result.get("source") or ""

    conn = db_conn_factory()
    findings = []
    try:
        active_keys = set()
        newest_date = ""
        for row in rows:
            tag = str(row.get("tag") or "")
            date = str(row.get("date") or "")
            newest_date = max(newest_date, date)
            status = str(row.get("status") or "ok").lower()
            item_key = f"{tag}|{date}"
            if status != "ok":
                active_keys.add(item_key)
                out_of_range = {
                    metric: row[metric]
                    for metric in ("pam", "pressure", "temperature", "differential")
                    if isinstance(row.get(metric), dict) and row[metric].get("status") != "ok"
                }
                findings.append(
                    record_finding(
                        conn,
                        agent_code="B1",
                        item_key=item_key,
                        title=f"{tag} fora do envelope em {date} (status {status})",
                        summary=(
                            f"Família {row.get('familyName') or row.get('family') or 'n/d'}, "
                            f"fluido {row.get('fluid') or 'n/d'}. Métricas fora da faixa: "
                            f"{', '.join(out_of_range) or 'n/d'}."
                        ),
                        severity=STATUS_SEVERITY.get(status, "warn"),
                        payload={"tag": tag, "date": date, "status": status, "out_of_range": out_of_range, "source": source_path},
                    )
                )

        # Resolve achados de tags/datas que não aparecem mais como problema.
        open_rows = conn.execute(
            "SELECT item_key FROM methodology_flow_items WHERE active=1 AND scope='agent:B1' AND status='aberto' AND item_key != 'B1|source_missing' AND item_key != 'B1|stale_snapshot'"
        ).fetchall()
        for row in open_rows:
            stored_key = row["item_key"][len("B1|"):]
            if stored_key not in active_keys:
                resolve_finding(conn, agent_code="B1", item_key=stored_key)

        # Sinaliza se a foto está velha (fonte não é recalculada em tempo real).
        stale = False
        if newest_date:
            try:
                age_days = (datetime.now().date() - datetime.strptime(newest_date, "%Y-%m-%d").date()).days
                stale = age_days > STALE_AFTER_DAYS
            except Exception:
                age_days = None
            if stale:
                findings.append(
                    record_finding(
                        conn,
                        agent_code="B1",
                        item_key="stale_snapshot",
                        title=f"Dados de envelope de medição desatualizados ({age_days} dias)",
                        summary=(
                            f"O snapshot mais recente em limitMonitors é de {newest_date}, {age_days} dias atrás. "
                            "Os achados acima podem não refletir o estado atual dos instrumentos."
                        ),
                        severity="info",
                        payload={"newest_date": newest_date, "age_days": age_days, "source": source_path},
                    )
                )
            else:
                resolve_finding(conn, agent_code="B1", item_key="stale_snapshot")
    finally:
        conn.close()

    return {
        "agent_code": "B1",
        "checked_rows": len(rows),
        "newest_snapshot_date": newest_date,
        "open_findings": len(findings),
        "findings": findings,
    }
