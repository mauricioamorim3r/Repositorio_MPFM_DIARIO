"""
services/agents/agent_findings_service.py
─────────────────────────────────────────────────────────────────────────────
Camada compartilhada de escrita/leitura para os agentes de monitoramento
descritos em docs/agents/agentes_mpfm_end_to_end.md.

Reaproveita a tabela `methodology_flow_items` (já existente em db_schema.py e
usada pela trilha metodológica/assistente de IA) em vez de criar uma tabela
nova `agent_findings`. Convenção adotada:

- scope     = "agent:<codigo>"           ex.: "agent:A1", "agent:C1"
- item_key  = "<codigo>|<referencia>"    ex.: "A1|2026-09-29|B05"
- item_type = "achado_agente" (achados N1) ou "proposta_agente" (referência
              a uma ai_action_requests criada pelo agente, nível N2)
- run_id    permanece NULL (não há reconciliação associada); confirmado que
  o SQLite aceita FK nula mesmo com PRAGMA foreign_keys=ON.

Um achado (`record_finding`) é idempotente por (scope, item_key): se já
existir um achado aberto com a mesma chave, ele é atualizado (toca
updated_at, refaz o summary/payload) em vez de duplicar uma linha por
execução do agendador.
"""

from __future__ import annotations

from datetime import datetime
import json
from typing import Any

SEVERITY_LEVELS = {"info", "warn", "error"}


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _json_dumps(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except Exception:
        return "{}"


def ensure_tables(conn) -> None:
    """Rede de segurança: cria methodology_flow_items caso o schema principal
    ainda não tenha sido aplicado nesta conexão (idempotente)."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS methodology_flow_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            item_type TEXT NOT NULL DEFAULT 'nota',
            scope TEXT DEFAULT 'run',
            item_key TEXT DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'aberto',
            owner TEXT DEFAULT '',
            due_date TEXT DEFAULT '',
            summary TEXT DEFAULT '',
            payload_json TEXT DEFAULT '{}',
            active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(run_id) REFERENCES recon_runs(id)
        );
        CREATE INDEX IF NOT EXISTS idx_methodology_flow_items_scope
            ON methodology_flow_items(active, scope, item_type, status, item_key);
        """
    )


def record_finding(
    conn,
    *,
    agent_code: str,
    item_key: str,
    title: str,
    summary: str = "",
    severity: str = "info",
    status: str = "aberto",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Grava (ou atualiza, se já aberto) um achado N1 de um agente de
    monitoramento. Nunca escreve fora de methodology_flow_items; nunca toca
    em tabelas operacionais."""
    if severity not in SEVERITY_LEVELS:
        severity = "info"
    ensure_tables(conn)
    scope = f"agent:{agent_code}"
    full_key = f"{agent_code}|{item_key}"
    now = _now()
    payload = dict(payload or {})
    payload["severity"] = severity
    payload["agent_code"] = agent_code

    existing = conn.execute(
        """
        SELECT id FROM methodology_flow_items
        WHERE active=1 AND scope=? AND item_key=? AND item_type='achado_agente' AND status='aberto'
        ORDER BY id DESC LIMIT 1
        """,
        (scope, full_key),
    ).fetchone()

    if existing:
        item_id = int(existing[0])
        conn.execute(
            """
            UPDATE methodology_flow_items
            SET title=?, status=?, summary=?, payload_json=?, updated_at=?
            WHERE id=?
            """,
            (title[:180], status, summary[:4000], _json_dumps(payload), now, item_id),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO methodology_flow_items(
                run_id, item_type, scope, item_key, title, status, owner, due_date,
                summary, payload_json, active, created_at, updated_at
            ) VALUES(NULL,'achado_agente',?,?,?,?,?,?,?,?,1,?,?)
            """,
            (
                scope,
                full_key,
                title[:180],
                status,
                f"agent:{agent_code}",
                "",
                summary[:4000],
                _json_dumps(payload),
                now,
                now,
            ),
        )
        item_id = int(cur.lastrowid)
    conn.commit()
    return {"id": item_id, "agent_code": agent_code, "item_key": full_key, "status": status, "severity": severity}


def resolve_finding(conn, *, agent_code: str, item_key: str) -> None:
    """Fecha um achado quando a próxima execução do agente não o reproduz
    mais (ex.: o arquivo que faltava chegou)."""
    ensure_tables(conn)
    conn.execute(
        """
        UPDATE methodology_flow_items
        SET status='resolvido', updated_at=?
        WHERE active=1 AND scope=? AND item_key=? AND item_type='achado_agente' AND status='aberto'
        """,
        (_now(), f"agent:{agent_code}", f"{agent_code}|{item_key}"),
    )
    conn.commit()


def list_open_item_keys(conn, *, agent_code: str) -> list[str]:
    """Retorna as chaves (sem o prefixo do agente) dos achados ainda abertos,
    para que agentes de janela diária possam reavaliar dias anteriores."""
    ensure_tables(conn)
    prefix = f"{agent_code}|"
    rows = conn.execute(
        """
        SELECT item_key FROM methodology_flow_items
        WHERE active=1 AND scope=? AND item_type='achado_agente' AND status='aberto'
        """,
        (f"agent:{agent_code}",),
    ).fetchall()
    keys = []
    for row in rows:
        full_key = str(row[0] or "")
        if full_key.startswith(prefix):
            keys.append(full_key[len(prefix):])
    return keys


def list_findings(
    conn,
    *,
    agent_code: str = "",
    status: str = "aberto",
    limit: int = 200,
) -> list[dict[str, Any]]:
    ensure_tables(conn)
    sql = "SELECT * FROM methodology_flow_items WHERE active=1 AND item_type='achado_agente'"
    params: list[Any] = []
    if agent_code:
        sql += " AND scope=?"
        params.append(f"agent:{agent_code}")
    if status and status != "all":
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY updated_at DESC, id DESC LIMIT ?"
    params.append(max(1, min(int(limit or 200), 500)))
    rows = conn.execute(sql, params).fetchall()
    out = []
    for row in rows:
        data = dict(row)
        try:
            data["payload"] = json.loads(data.get("payload_json") or "{}")
        except Exception:
            data["payload"] = {}
        out.append(data)
    return out


def propose_action(
    conn,
    *,
    agent_code: str,
    action_type: str,
    target_area: str,
    title: str,
    summary: str = "",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Cria uma proposta N2 (ai_action_requests, status='pending') para um
    agente que precisa de aprovação humana (ex.: C1 candidatando XML 042).
    Nunca aprova sozinho; reaproveita a mesma fila que já existe para o
    assistente de IA em /api/ai/actions."""
    now = _now()
    payload = dict(payload or {})
    payload["agent_code"] = agent_code
    cur = conn.execute(
        """
        INSERT INTO ai_action_requests(
            conversation_id, message_id, action_type, target_area, title, summary,
            source_content, payload_json, status, requested_by, created_at
        ) VALUES(NULL,NULL,?,?,?,?,?,?, 'pending', ?, ?)
        """,
        (
            action_type,
            target_area,
            title[:180],
            summary[:4000],
            "",
            _json_dumps(payload),
            f"agent:{agent_code}",
            now,
        ),
    )
    conn.commit()
    return {"id": int(cur.lastrowid), "agent_code": agent_code, "status": "pending"}
