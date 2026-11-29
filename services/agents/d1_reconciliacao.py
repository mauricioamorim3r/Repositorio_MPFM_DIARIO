"""
services/agents/d1_reconciliacao.py
─────────────────────────────────────────────────────────────────────────────
Agente D1 — Reconciliação MPFM × Separador (nível N1: observa e alerta).

Verifica, para os 3 grupos oficiais (mesmos de services.monthly_reports:
PE-04×Riser P5, PE-02×Riser P2, PW-104DA×Riser P4), se existe execução de
reconciliação (`recon_runs`) na janela recente e se há alinhamento
SEP↔MPFM ativo (`sep_alignments`) para o banco do grupo.

Nesta instância (confirmado nesta sessão): `sep_alignments` não tem nenhuma
linha ativa e `recon_runs` não tem registro em setembro/2026 — o achado mais
provável deste agente é justamente expor essa lacuna de configuração, não
calcular desvio (o cálculo em si já existe em POST /api/recon/calcular).

Pergunta que responde: "O MPFM bate com o teste de poço?"
"""

from __future__ import annotations

from datetime import datetime, timedelta

from services.monthly_reports import DEFAULT_MONTHLY_REPORT_GROUPS
from services.agents.agent_findings_service import record_finding, resolve_finding

WINDOW_DAYS = 30


def run(db_conn_factory, *, window_days: int = WINDOW_DAYS) -> dict:
    date_from = (datetime.now().date() - timedelta(days=window_days)).isoformat()
    conn = db_conn_factory()
    findings = []
    try:
        for group in DEFAULT_MONTHLY_REPORT_GROUPS:
            subsea_bank = group["subsea_bank"]
            topside_bank = group["topside_bank"]

            runs_count = conn.execute(
                "SELECT COUNT(*) FROM recon_runs WHERE bank IN (?, ?) AND day_ref >= ?",
                (subsea_bank, topside_bank, date_from),
            ).fetchone()[0]
            alignments_count = conn.execute(
                "SELECT COUNT(*) FROM sep_alignments WHERE bank IN (?, ?) AND is_active=1",
                (subsea_bank, topside_bank),
            ).fetchone()[0]

            item_key = f"{group['key']}"
            if runs_count == 0 or alignments_count == 0:
                reasons = []
                if alignments_count == 0:
                    reasons.append("nenhum alinhamento SEP↔MPFM ativo cadastrado")
                if runs_count == 0:
                    reasons.append(f"nenhuma execução de reconciliação nos últimos {window_days} dias")
                findings.append(
                    record_finding(
                        conn,
                        agent_code="D1",
                        item_key=item_key,
                        title=f"Reconciliação não realizada para {group['title']}",
                        summary=(
                            f"Bancos {subsea_bank}/{topside_bank}: {'; '.join(reasons)}. "
                            "Cálculo disponível em POST /api/recon/calcular, mas depende de "
                            "alinhamento SEP↔MPFM cadastrado antes de rodar."
                        ),
                        severity="warn",
                        payload={
                            "group_key": group["key"],
                            "subsea_bank": subsea_bank,
                            "topside_bank": topside_bank,
                            "runs_count": runs_count,
                            "alignments_count": alignments_count,
                            "window_days": window_days,
                        },
                    )
                )
            else:
                resolve_finding(conn, agent_code="D1", item_key=item_key)
    finally:
        conn.close()

    return {
        "agent_code": "D1",
        "window_days": window_days,
        "groups_checked": len(DEFAULT_MONTHLY_REPORT_GROUPS),
        "open_findings": len(findings),
        "findings": findings,
    }
