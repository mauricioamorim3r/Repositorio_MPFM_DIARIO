"""
services/agents/scheduler.py
─────────────────────────────────────────────────────────────────────────────
Agendador de todos os agentes de monitoramento (docs/agents/roadmap.csv):
A1, A2, A3, B1, B2, B3, C1, C2, C3, C4, C5, D1, D2, D3, E1, E2, F1, F2, F3, F0
— mais a rotina de suporte DASHREFRESH (regeneração do snapshot do Painel do
Operador, agenda própria e mais espaçada; ver
services/agents/dashboard_snapshot_refresh.py).

Desligado por padrão. Ativado com MPFM_AGENTS_ENABLED=true (ciclo completo) e/ou
MPFM_DASHBOARD_REFRESH_ENABLED=true (regeneração do snapshot) no .env — cada
instalação decide quando ligar a vigilância automática, sem depender de
reescrever código. Todos os jobs são N1 (só leem e gravam achados) ou N2
(só propõem, nunca aprovam), conforme a governança do guia de agentes;
nenhum job aqui tem permissão de escrita em tabelas operacionais. F2
(backup/recuperação) é o único N3, e mesmo assim só confirma que o backup
já rodou — nunca dispara backup/restore sozinho.

Execução manual (sem esperar o agendador) fica disponível via
POST /api/agents/{codigo}/run-now e POST /api/agents/dashboard-refresh/run-now,
registrados em routes/agents_routes.py.
"""

from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

_scheduler = None
_last_run: dict[str, dict] = {}
_last_run_lock = threading.Lock()


def _record_last_run(agent_code: str, result: dict | None, error: str | None) -> None:
    with _last_run_lock:
        _last_run[agent_code] = {
            "ran_at": datetime.now().replace(microsecond=0).isoformat(),
            "ok": error is None,
            "error": error,
            "result": result,
        }


def get_agents_status() -> dict:
    with _last_run_lock:
        return {
            "enabled": _scheduler is not None,
            "jobs": dict(_last_run),
        }


def run_agent_now(
    agent_code: str,
    db_conn_factory,
    normalize_tag_name=None,
    month_pt=None,
    output_dir=None,
    module_root=None,
    backup_dir=None,
) -> dict:
    """Executa um agente imediatamente, fora da agenda (uso manual/teste).
    Levanta ValueError se o código não for reconhecido."""
    from services.agents import (
        a1_vigia_arquivos,
        a2_completude,
        a3_qualidade_parsing,
        b1_envelope_medicao,
        b2_cv_criterios,
        b3_calibracao,
        c1_xml042,
        c2_cartas_anp,
        c3_sgmfm,
        c4_relatorios_periodicos,
        c5_prazos,
        d1_reconciliacao,
        d2_balanco_tanque_gas,
        d3_amostragem_qualidade,
        e1_alarmes,
        e2_checklist_diario,
        f0_orquestrador,
        f1_auditor,
        f2_backup_recuperacao,
        f3_exportacao_distribuicao,
    )

    runners = {
        "A1": lambda: a1_vigia_arquivos.run(db_conn_factory),
        "A2": lambda: a2_completude.run(db_conn_factory),
        "A3": lambda: a3_qualidade_parsing.run(db_conn_factory),
        "B1": lambda: b1_envelope_medicao.run(module_root, db_conn_factory),
        "B2": lambda: b2_cv_criterios.run(db_conn_factory),
        "B3": lambda: b3_calibracao.run(module_root, db_conn_factory),
        "C1": lambda: c1_xml042.run(db_conn_factory, normalize_tag_name),
        "C2": lambda: c2_cartas_anp.run(db_conn_factory),
        "C3": lambda: c3_sgmfm.run(db_conn_factory),
        "C4": lambda: c4_relatorios_periodicos.run(db_conn_factory, normalize_tag_name, month_pt, output_dir),
        "C5": lambda: c5_prazos.run(db_conn_factory),
        "D1": lambda: d1_reconciliacao.run(db_conn_factory),
        "D2": lambda: d2_balanco_tanque_gas.run(db_conn_factory),
        "D3": lambda: d3_amostragem_qualidade.run(db_conn_factory),
        "E1": lambda: e1_alarmes.run(db_conn_factory),
        "E2": lambda: e2_checklist_diario.run(db_conn_factory),
        "F1": lambda: f1_auditor.run(db_conn_factory),
        "F2": lambda: f2_backup_recuperacao.run(db_conn_factory, backup_dir),
        "F3": lambda: f3_exportacao_distribuicao.run(db_conn_factory, output_dir),
        "F0": lambda: f0_orquestrador.run(db_conn_factory),
    }
    fn = runners.get(agent_code.upper())
    if fn is None:
        raise ValueError(f"Agente desconhecido: {agent_code}. Disponíveis: {', '.join(runners)}")

    try:
        result = fn()
        _record_last_run(agent_code.upper(), result, None)
        return result
    except Exception as exc:
        logger.exception("Agente %s falhou", agent_code)
        _record_last_run(agent_code.upper(), None, str(exc))
        raise


def _run_daily_cycle(db_conn_factory, normalize_tag_name, month_pt, output_dir, module_root, backup_dir) -> None:
    """Ordem A -> B -> C -> D -> E -> F recomendada no guia (A confirma que o
    dado chegou e fechou; B checa envelope/calibração/CV; C cobre
    regulatório; D reconciliação/balanço/amostragem; E operação/alarmes;
    F1 audita conformidade e F0 fecha com o digest consolidado).

    Agentes pausados (agent_settings.enabled=0) são pulados aqui — mas
    continuam disponíveis para execução manual via run_agent_now/run-now."""
    from services.agents.agent_settings_service import get_all_settings

    order = (
        "A1", "A2", "A3",
        "B1", "B2", "B3",
        "C1", "C2", "C3", "C4", "C5",
        "D1", "D2", "D3",
        "E1", "E2",
        "F1", "F2", "F3", "F0",
    )

    settings_conn = db_conn_factory()
    try:
        settings = get_all_settings(settings_conn)
    finally:
        settings_conn.close()

    for code in order:
        if settings.get(code, True) is False:
            with _last_run_lock:
                _last_run[code] = {
                    "ran_at": datetime.now().replace(microsecond=0).isoformat(),
                    "ok": None,
                    "error": None,
                    "result": {"skipped": True, "reason": "paused"},
                }
            continue
        try:
            run_agent_now(code, db_conn_factory, normalize_tag_name, month_pt, output_dir, module_root, backup_dir)
        except Exception:
            # Um agente falhar não deve impedir os demais de rodar; o erro já
            # fica registrado em _last_run para observabilidade.
            continue


def run_dashboard_refresh_now(module_root, db_conn_factory, *, timeout_seconds: int = 600) -> dict:
    """Executa a regeneração do snapshot do Painel do Operador imediatamente
    (fora da agenda). Pode levar até `timeout_seconds` para retornar."""
    from services.agents import dashboard_snapshot_refresh

    try:
        result = dashboard_snapshot_refresh.run(module_root, db_conn_factory, timeout_seconds=timeout_seconds)
        _record_last_run(dashboard_snapshot_refresh.AGENT_CODE, result, None if result.get("ok") else "falhou/timeout")
        return result
    except Exception as exc:
        logger.exception("Regeneração do snapshot falhou")
        _record_last_run("DASHREFRESH", None, str(exc))
        raise


def start_scheduler(
    db_conn_factory,
    normalize_tag_name=None,
    month_pt=None,
    output_dir=None,
    module_root=None,
    backup_dir=None,
) -> bool:
    """Inicia o(s) agendador(es) conforme as flags de ambiente:
    - MPFM_AGENTS_ENABLED: ciclo completo a cada MPFM_AGENTS_INTERVAL_MINUTES.
    - MPFM_DASHBOARD_REFRESH_ENABLED: regeneração do snapshot do Painel do
      Operador a cada MPFM_DASHBOARD_REFRESH_INTERVAL_HOURS (job separado,
      com timeout próprio — não compartilha ciclo com os agentes porque pode
      demorar minutos por depender de uma pasta OneDrive).
    Retorna True se pelo menos um dos dois foi iniciado."""
    global _scheduler
    agents_enabled = os.getenv("MPFM_AGENTS_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
    refresh_enabled = os.getenv("MPFM_DASHBOARD_REFRESH_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
    if not agents_enabled and not refresh_enabled:
        logger.info("[agents] MPFM_AGENTS_ENABLED e MPFM_DASHBOARD_REFRESH_ENABLED=false — nada a iniciar.")
        return False
    if _scheduler is not None:
        return True

    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler(daemon=True)

    if agents_enabled:
        interval_minutes = max(5, int(os.getenv("MPFM_AGENTS_INTERVAL_MINUTES", "60")))
        scheduler.add_job(
            _run_daily_cycle,
            "interval",
            minutes=interval_minutes,
            args=[db_conn_factory, normalize_tag_name, month_pt, output_dir, module_root, backup_dir],
            id="mpfm_agents_daily_cycle",
            next_run_time=datetime.now() + timedelta(seconds=30),
            max_instances=1,
            coalesce=True,
        )
        logger.info("[agents] Ciclo completo (20 agentes) agendado a cada %s min.", interval_minutes)

    if refresh_enabled:
        interval_hours = max(1, int(os.getenv("MPFM_DASHBOARD_REFRESH_INTERVAL_HOURS", "24")))
        timeout_seconds = max(60, int(os.getenv("MPFM_DASHBOARD_REFRESH_TIMEOUT_SECONDS", "600")))
        scheduler.add_job(
            run_dashboard_refresh_now,
            "interval",
            hours=interval_hours,
            args=[module_root, db_conn_factory],
            kwargs={"timeout_seconds": timeout_seconds},
            id="mpfm_dashboard_snapshot_refresh",
            next_run_time=datetime.now() + timedelta(minutes=2),
            max_instances=1,
            coalesce=True,
        )
        logger.info(
            "[agents] Regeneração do snapshot do Painel do Operador agendada a cada %s h (timeout %ss).",
            interval_hours, timeout_seconds,
        )

    scheduler.start()
    _scheduler = scheduler
    return True


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
