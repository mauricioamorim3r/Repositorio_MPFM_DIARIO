"""
services/agents/c4_relatorios_periodicos.py
─────────────────────────────────────────────────────────────────────────────
Agente C4 — Relatórios Periódicos (nível N2: prepara e aguarda aprovação).

Confirma que o relatório mensal do mês fechado anterior foi gerado com dados
completos, antes de propor a um humano que revise/aprove o fechamento.
Reaproveita build_monthly_report_payload (o mesmo motor por trás de
GET /api/monthly-reports/preview, validado nesta sessão) e o workbook Excel
mensal (data/outputs/MPFM_<MES>_<ANO>.xlsx) — não recalcula nada, só confere
se o que já existe está completo e dentro do prazo.

Escopo desta primeira versão: apenas o relatório MENSAL. O relatório
semestral citado no guia fica para uma iteração futura (formato e
periodicidade ainda não mapeados de forma tão direta quanto o mensal).

Pergunta que responde: "O relatório mensal do mês fechado já foi gerado,
com dados completos, e está pronto para revisão?"
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from services.importing import excel_name
from services.monthly_reports import build_monthly_report_payload
from services.agents.agent_findings_service import propose_action, record_finding, resolve_finding


def _previous_month(today: datetime) -> str:
    first_of_this_month = today.replace(day=1)
    last_day_prev_month = first_of_this_month - timedelta(days=1)
    return last_day_prev_month.strftime("%Y-%m")


def run(
    db_conn_factory,
    normalize_tag_name,
    month_pt: dict,
    output_dir: Path,
    *,
    month: str = "",
) -> dict:
    target_month = month or _previous_month(datetime.now())
    yr, mo = target_month.split("-")
    workbook_path = Path(output_dir) / excel_name(month_pt, yr, mo)
    file_exists = workbook_path.exists()

    payload = build_monthly_report_payload(
        db_conn_factory,
        month=target_month,
        mode="default",
        group_key="",
        custom={},
        normalize_tag_name=normalize_tag_name,
        month_pt=month_pt,
    )
    summary = payload.get("summary") or {}
    days_in_period = int(summary.get("days_in_period") or 0)
    days_with_mpfm = int(summary.get("days_with_mpfm") or 0)
    coverage_complete = days_in_period > 0 and days_with_mpfm >= days_in_period

    item_key = f"monthly_report|{target_month}"
    conn = db_conn_factory()
    finding = None
    proposal = None
    try:
        if not file_exists:
            finding = record_finding(
                conn,
                agent_code="C4",
                item_key=item_key,
                title=f"Relatório mensal de {target_month} não foi gerado",
                summary=f"Não existe workbook em {workbook_path} para o mês fechado {target_month}.",
                severity="error",
                payload={"month": target_month, "workbook_path": str(workbook_path), "file_exists": False},
            )
        elif not coverage_complete:
            finding = record_finding(
                conn,
                agent_code="C4",
                item_key=item_key,
                title=f"Relatório mensal de {target_month} incompleto ({days_with_mpfm}/{days_in_period} dias)",
                summary=(
                    f"O workbook existe em {workbook_path}, mas a cobertura MPFM é de "
                    f"{days_with_mpfm}/{days_in_period} dias no mês fechado {target_month}."
                ),
                severity="warn",
                payload={
                    "month": target_month,
                    "workbook_path": str(workbook_path),
                    "days_in_period": days_in_period,
                    "days_with_mpfm": days_with_mpfm,
                },
            )
        else:
            resolve_finding(conn, agent_code="C4", item_key=item_key)
            already_proposed = conn.execute(
                """
                SELECT id FROM ai_action_requests
                WHERE requested_by='agent:C4' AND action_type='nota_fechamento'
                  AND payload_json LIKE ?
                """,
                (f'%"month": "{target_month}"%',),
            ).fetchone()
            if not already_proposed:
                proposal = propose_action(
                    conn,
                    agent_code="C4",
                    action_type="nota_fechamento",
                    target_area="fechamento",
                    title=f"Relatório mensal de {target_month} pronto para revisão",
                    summary=(
                        f"Workbook gerado em {workbook_path.name}, cobertura MPFM {days_with_mpfm}/{days_in_period} "
                        f"dias completa. Pronto para um humano revisar e confirmar o envio/fechamento."
                    ),
                    payload={
                        "month": target_month,
                        "workbook_path": str(workbook_path),
                        "days_in_period": days_in_period,
                        "days_with_mpfm": days_with_mpfm,
                    },
                )
    finally:
        conn.close()

    return {
        "agent_code": "C4",
        "month": target_month,
        "file_exists": file_exists,
        "coverage_complete": coverage_complete,
        "days_with_mpfm": days_with_mpfm,
        "days_in_period": days_in_period,
        "finding": finding,
        "proposal": proposal,
    }
