"""
services/agents/b3_calibracao.py
─────────────────────────────────────────────────────────────────────────────
Agente B3 — Calibração de Instrumentos (nível N1: observa e alerta).

Mesma decisão de B1: vigia o resultado já calculado em
Painel_Operador/dashboard-anp-radar/src/data/dashboard-data.json (bloco
"calibrationControl"), que já traz `status`, `days_to_expiry`, `overdue` e
`expiry_soon` por instrumento/certificado. Não recalcula prazos de
calibração — só observa o que a fonte já concluiu.

Alimenta o mesmo canal de achados consultado por C5/F1 (mesma convenção de
scope/item_key dos demais agentes).

Pergunta que responde: "Algum instrumento está com calibração vencida ou
próxima do vencimento?"
"""

from __future__ import annotations

from pathlib import Path

from services.painel_operador.staging_service import PainelOperadorStagingService
from services.agents.agent_findings_service import record_finding, resolve_finding


def run(module_root: Path, db_conn_factory) -> dict:
    service = PainelOperadorStagingService(Path(module_root))
    try:
        result = service.data(["calibrationControl"])
    except FileNotFoundError as exc:
        conn = db_conn_factory()
        try:
            finding = record_finding(
                conn,
                agent_code="B3",
                item_key="source_missing",
                title="Dados de calibração (calibrationControl) não encontrados",
                summary=str(exc),
                severity="warn",
                payload={"error": str(exc)},
            )
        finally:
            conn.close()
        return {"agent_code": "B3", "error": str(exc), "findings": [finding]}

    cc = (result.get("data") or {}).get("calibrationControl") or {}
    rows = cc.get("rows") or []
    source_path = result.get("source") or ""

    conn = db_conn_factory()
    findings = []
    try:
        active_keys = set()
        for row in rows:
            tag = str(row.get("tag") or "")
            certificate = str(row.get("certificate") or "")
            overdue = bool(row.get("overdue"))
            expiry_soon = bool(row.get("expiry_soon"))
            if not (overdue or expiry_soon):
                continue
            item_key = f"{tag}|{certificate}"
            active_keys.add(item_key)
            days = row.get("days_to_expiry")
            severity = "error" if overdue else "warn"
            title = (
                f"Calibração vencida: {tag} ({row.get('equipment') or 'n/d'})"
                if overdue
                else f"Calibração vencendo em breve: {tag} ({row.get('equipment') or 'n/d'})"
            )
            summary = (
                f"Sistema: {row.get('system') or 'n/d'} | Certificado: {certificate or 'n/d'} | "
                f"Última calibração: {row.get('last_calibration') or 'n/d'} | "
                f"Próxima: {row.get('next_calibration') or 'n/d'} | "
                f"Dias para vencimento: {days if days is not None else 'n/d'} | Status: {row.get('status') or 'n/d'}."
            )
            findings.append(
                record_finding(
                    conn,
                    agent_code="B3",
                    item_key=item_key,
                    title=title,
                    summary=summary,
                    severity=severity,
                    payload={
                        "tag": tag,
                        "certificate": certificate,
                        "days_to_expiry": days,
                        "overdue": overdue,
                        "expiry_soon": expiry_soon,
                        "next_calibration": row.get("next_calibration"),
                        "source": source_path,
                    },
                )
            )

        open_rows = conn.execute(
            "SELECT item_key FROM methodology_flow_items WHERE active=1 AND scope='agent:B3' AND status='aberto' AND item_key != 'B3|source_missing'"
        ).fetchall()
        for row in open_rows:
            stored_key = row["item_key"][len("B3|"):]
            if stored_key not in active_keys:
                resolve_finding(conn, agent_code="B3", item_key=stored_key)
    finally:
        conn.close()

    return {
        "agent_code": "B3",
        "checked_rows": len(rows),
        "open_findings": len(findings),
        "findings": findings,
    }
