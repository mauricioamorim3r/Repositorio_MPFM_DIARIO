"""
services/agents/agent_settings_service.py
─────────────────────────────────────────────────────────────────────────────
Liga/desliga cada agente individualmente, sem exigir reinício do servidor.
Persistido em `agent_settings` (1 linha por agente pausado; ausência de
linha = habilitado). Consultado por scheduler._run_daily_cycle antes de
disparar cada agente no ciclo automático.

Execução manual (POST /api/agents/{codigo}/run-now) NÃO respeita esta
tabela de propósito — um agente pausado ainda pode ser testado manualmente
antes de reativar; só o ciclo agendado pula agentes pausados.
"""

from __future__ import annotations

from datetime import datetime


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def ensure_table(conn) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS agent_settings (
            agent_code TEXT PRIMARY KEY,
            enabled INTEGER DEFAULT 1,
            updated_at TEXT DEFAULT '',
            updated_by TEXT DEFAULT ''
        );
        """
    )


def get_all_settings(conn) -> dict[str, bool]:
    """Retorna {codigo: enabled} apenas para agentes com linha explícita
    (ausência de linha = habilitado, tratado pelo chamador)."""
    ensure_table(conn)
    rows = conn.execute("SELECT agent_code, enabled FROM agent_settings").fetchall()
    return {row["agent_code"]: bool(row["enabled"]) for row in rows}


def is_enabled(conn, agent_code: str) -> bool:
    ensure_table(conn)
    row = conn.execute("SELECT enabled FROM agent_settings WHERE agent_code=?", (agent_code,)).fetchone()
    return True if row is None else bool(row["enabled"])


def set_enabled(conn, agent_code: str, enabled: bool, *, updated_by: str = "user") -> None:
    ensure_table(conn)
    now = _now()
    conn.execute(
        """
        INSERT INTO agent_settings(agent_code, enabled, updated_at, updated_by)
        VALUES(?,?,?,?)
        ON CONFLICT(agent_code) DO UPDATE SET enabled=excluded.enabled, updated_at=excluded.updated_at, updated_by=excluded.updated_by
        """,
        (agent_code, 1 if enabled else 0, now, updated_by),
    )
    conn.commit()


def set_enabled_bulk(conn, agent_codes: list[str], enabled: bool, *, updated_by: str = "user") -> int:
    for code in agent_codes:
        set_enabled(conn, code, enabled, updated_by=updated_by)
    return len(agent_codes)
