"""
services/agents/f2_backup_recuperacao.py
─────────────────────────────────────────────────────────────────────────────
Agente F2 — Backup e Recuperação (nível N3: só observa/confirma; a execução
real de backup/restore continua nas rotas /api/admin/backup-*/recovery/*
já existentes — este agente nunca dispara uma operação destrutiva sozinho,
apenas confirma que o backup diário aconteceu).

Verifica se existe um backup (`data/backups/mpfm_daily_*.db`) recente,
segundo a mesma convenção de nome usada por `_backup_db_now` em server.py.

Pergunta que responde: "Está seguro executar essa operação destrutiva?"
(parcialmente: confirma que existe uma rede de segurança recente)
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from services.agents.agent_findings_service import record_finding, resolve_finding

STALE_AFTER_HOURS = 30


def run(db_conn_factory, backup_dir: Path) -> dict:
    backup_dir = Path(backup_dir)
    conn = db_conn_factory()
    findings = []
    try:
        if not backup_dir.exists():
            findings.append(
                record_finding(
                    conn,
                    agent_code="F2",
                    item_key="missing_dir",
                    title="Pasta de backups não encontrada",
                    summary=f"Caminho esperado não existe: {backup_dir}",
                    severity="error",
                    payload={"backup_dir": str(backup_dir)},
                )
            )
            return {"agent_code": "F2", "error": "missing_dir", "open_findings": len(findings), "findings": findings}

        backups = sorted(backup_dir.glob("mpfm_daily_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
        item_key = "freshness"
        if not backups:
            findings.append(
                record_finding(
                    conn,
                    agent_code="F2",
                    item_key=item_key,
                    title="Nenhum backup diário encontrado",
                    summary=f"Nenhum arquivo mpfm_daily_*.db em {backup_dir}.",
                    severity="error",
                    payload={"backup_dir": str(backup_dir)},
                )
            )
            return {"agent_code": "F2", "latest_backup": None, "open_findings": len(findings), "findings": findings}

        latest = backups[0]
        age_hours = (datetime.now().timestamp() - latest.stat().st_mtime) / 3600.0

        if age_hours > STALE_AFTER_HOURS:
            findings.append(
                record_finding(
                    conn,
                    agent_code="F2",
                    item_key=item_key,
                    title=f"Backup diário desatualizado ({age_hours:.0f}h)",
                    summary=f"Último backup: {latest.name}, há {age_hours:.0f}h. Esperado a cada 24h.",
                    severity="warn",
                    payload={"latest_backup": latest.name, "age_hours": round(age_hours, 1)},
                )
            )
        else:
            resolve_finding(conn, agent_code="F2", item_key=item_key)
    finally:
        conn.close()

    return {
        "agent_code": "F2",
        "latest_backup": latest.name,
        "age_hours": round(age_hours, 1),
        "total_backups": len(backups),
        "open_findings": len(findings),
        "findings": findings,
    }
