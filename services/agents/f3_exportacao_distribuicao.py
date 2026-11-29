"""
services/agents/f3_exportacao_distribuicao.py
─────────────────────────────────────────────────────────────────────────────
Agente F3 — Exportação e Distribuição (nível N2: prepara/confirma, não
envia nada sozinho).

Escopo reduzido nesta primeira versão: confirma que o lote XML 042 do mês
corrente (`xml042_lote_<AAAA-MM>.zip`, mesmo nome usado pela exportação em
lote já existente) foi gerado. Não há mecanismo de distribuição
(e-mail/upload) neste código para os demais artefatos citados no guia
(BOE mensal, cartas de poço) — implementar isso exigiria decisão de produto
sobre canal de envio, fora do escopo desta rodada.

Pergunta que responde: "Os relatórios já estão prontos para quem precisa?"
(parcialmente: só confirma geração do lote XML 042, não envio)
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from services.agents.agent_findings_service import record_finding, resolve_finding


def run(db_conn_factory, output_dir: Path, *, month: str = "") -> dict:
    target_month = month or datetime.now().strftime("%Y-%m")
    output_dir = Path(output_dir)
    expected_name = f"xml042_lote_{target_month}.zip"
    expected_path = output_dir / expected_name

    conn = db_conn_factory()
    findings = []
    try:
        item_key = f"lote_xml042|{target_month}"
        if not expected_path.exists():
            findings.append(
                record_finding(
                    conn,
                    agent_code="F3",
                    item_key=item_key,
                    title=f"Lote XML 042 de {target_month} ainda não foi gerado",
                    summary=f"Não existe {expected_path}. Gerar via rotina de exportação em lote existente.",
                    severity="info",
                    payload={"month": target_month, "expected_path": str(expected_path)},
                )
            )
        else:
            resolve_finding(conn, agent_code="F3", item_key=item_key)
    finally:
        conn.close()

    return {
        "agent_code": "F3",
        "month": target_month,
        "expected_path": str(expected_path),
        "exists": expected_path.exists(),
        "open_findings": len(findings),
        "findings": findings,
    }
