"""
routes/agents_routes.py
─────────────────────────────────────────────────────────────────────────────
Expõe o estado de todos os agentes de monitoramento (A1, A2, A3, B1, B2, B3,
C1, C2, C3, C4, C5, D1, D2, D3, E1, E2, F1, F2, F3, F0) e da rotina de
suporte DASHREFRESH (regeneração do snapshot do Painel do Operador):

- GET  /api/agents/registry        → metadados estáticos (missão, dados, config) de cada agente
- GET  /api/agents/overview        → 1 chamada com status+achados+propostas+pausado por agente (para a grade)
- GET  /api/agents/status          → agenda ativa? última execução de cada agente
- GET  /api/agents/findings        → achados abertos/gerais (methodology_flow_items)
- GET  /api/agents/actions         → propostas N2 (ai_action_requests) filtradas por agente
- POST /api/agents/{codigo}/run-now → dispara um agente manualmente (fora da agenda)
- POST /api/agents/{codigo}/pause | /resume → pausa/retoma 1 agente no ciclo automático
- POST /api/agents/bulk-pause | /bulk-resume → pausa/retoma vários de uma vez
  (body opcional {"codes": [...]} ou {"layer": "B"}; sem nenhum dos dois = todos)
- POST /api/agents/dashboard-refresh/run-now → regenera o snapshot agora
  (pode levar minutos; usa o mesmo timeout de segurança da agenda)

Pausar só afeta o ciclo automático do agendador — execução manual
(run-now) continua funcionando mesmo com o agente pausado, de propósito
(permite testar antes de reativar). Nenhuma rota aqui aprova propostas de
agentes N2 (isso continua em /api/ai/actions/{id}/approve, já existente).
"""

from __future__ import annotations

import os

from fastapi import Body, HTTPException

from services.agents.agent_findings_service import list_findings
from services.agents.agent_settings_service import get_all_settings, set_enabled, set_enabled_bulk
from services.agents.registry import get_global_config, get_registry
from services.agents.scheduler import get_agents_status, run_agent_now, run_dashboard_refresh_now

VALID_AGENT_CODES = {
    "A1", "A2", "A3",
    "B1", "B2", "B3",
    "C1", "C2", "C3", "C4", "C5",
    "D1", "D2", "D3",
    "E1", "E2",
    "F1", "F2", "F3", "F0",
}
FINDINGS_AGENT_CODES = VALID_AGENT_CODES | {"DASHREFRESH"}


def register_agents_routes(app, ctx: dict) -> None:
    db_conn = ctx["db_conn"]
    normalize_tag_name = ctx.get("normalize_tag_name")
    month_pt = ctx.get("month_pt")
    output_dir = ctx.get("output_dir")
    module_root = ctx.get("module_root")
    backup_dir = ctx.get("backup_dir")

    @app.get("/api/agents/registry")
    def api_agents_registry():
        return {"agents": get_registry(), "global_config": get_global_config()}

    @app.get("/api/agents/overview")
    def api_agents_overview():
        status = get_agents_status()
        jobs = status.get("jobs") or {}
        conn = db_conn()
        try:
            settings = get_all_settings(conn)
            findings_rows = conn.execute(
                """
                SELECT scope, status, payload_json
                FROM methodology_flow_items
                WHERE active=1 AND item_type='achado_agente'
                """
            ).fetchall()
            open_by_agent: dict[str, dict[str, int]] = {}
            for row in findings_rows:
                code = str(row["scope"] or "").replace("agent:", "")
                bucket = open_by_agent.setdefault(code, {"aberto": 0, "resolvido": 0, "error": 0, "warn": 0, "info": 0})
                st = row["status"] or "aberto"
                bucket[st] = bucket.get(st, 0) + 1
                if st == "aberto":
                    import json as _json
                    try:
                        payload = _json.loads(row["payload_json"] or "{}")
                    except Exception:
                        payload = {}
                    sev = payload.get("severity") or "info"
                    bucket[sev] = bucket.get(sev, 0) + 1

            pending_rows = conn.execute(
                "SELECT requested_by, COUNT(*) AS n FROM ai_action_requests WHERE status='pending' AND requested_by LIKE 'agent:%' GROUP BY requested_by"
            ).fetchall()
            pending_by_agent = {str(r["requested_by"]).replace("agent:", ""): r["n"] for r in pending_rows}
        finally:
            conn.close()

        agents = []
        for entry in get_registry():
            code = entry["code"]
            job = jobs.get(code) or {}
            stats = open_by_agent.get(code, {})
            agents.append(
                {
                    **entry,
                    "enabled": settings.get(code, True),
                    "last_run": job.get("ran_at"),
                    "last_ok": job.get("ok"),
                    "last_error": job.get("error"),
                    "last_skipped": bool((job.get("result") or {}).get("skipped")) if isinstance(job.get("result"), dict) else False,
                    "open_findings": stats.get("aberto", 0),
                    "severity_breakdown": {k: stats.get(k, 0) for k in ("error", "warn", "info")},
                    "pending_proposals": pending_by_agent.get(code, 0),
                }
            )

        return {"scheduler_enabled": status.get("enabled", False), "agents": agents}

    @app.get("/api/agents/status")
    def api_agents_status():
        return get_agents_status()

    @app.get("/api/agents/findings")
    def api_agents_findings(agent_code: str = "", status: str = "aberto", limit: int = 200):
        code = agent_code.upper().strip()
        if code and code not in FINDINGS_AGENT_CODES:
            raise HTTPException(400, f"Agente inválido. Use um de: {', '.join(sorted(FINDINGS_AGENT_CODES))}")
        conn = db_conn()
        try:
            items = list_findings(conn, agent_code=code, status=status, limit=limit)
            return {"items": items}
        finally:
            conn.close()

    @app.get("/api/agents/actions")
    def api_agents_actions(agent_code: str = "", status: str = "pending", limit: int = 100):
        code = agent_code.upper().strip()
        conn = db_conn()
        try:
            sql = "SELECT * FROM ai_action_requests WHERE requested_by LIKE 'agent:%'"
            params: list = []
            if code:
                sql += " AND requested_by = ?"
                params.append(f"agent:{code}")
            if status and status != "all":
                sql += " AND status = ?"
                params.append(status)
            sql += " ORDER BY id DESC LIMIT ?"
            params.append(max(1, min(int(limit or 100), 300)))
            rows = conn.execute(sql, params).fetchall()
            return {"items": [dict(r) for r in rows]}
        finally:
            conn.close()

    @app.post("/api/agents/dashboard-refresh/run-now")
    def api_agents_dashboard_refresh_run_now():
        # Deve ser registrada antes de /api/agents/{agent_code}/run-now, senão a rota genérica a captura.
        timeout_seconds = max(60, int(os.getenv("MPFM_DASHBOARD_REFRESH_TIMEOUT_SECONDS", "600")))
        try:
            result = run_dashboard_refresh_now(module_root, db_conn, timeout_seconds=timeout_seconds)
            return {"ok": result.get("ok", False), "result": result}
        except Exception as exc:
            raise HTTPException(500, f"Falha ao regenerar o snapshot: {exc}")

    @app.post("/api/agents/{agent_code}/run-now")
    def api_agents_run_now(agent_code: str):
        code = agent_code.upper().strip()
        if code not in VALID_AGENT_CODES:
            raise HTTPException(400, f"Agente inválido. Use um de: {', '.join(sorted(VALID_AGENT_CODES))}")
        try:
            result = run_agent_now(code, db_conn, normalize_tag_name, month_pt, output_dir, module_root, backup_dir)
            return {"ok": True, "agent_code": code, "result": result}
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        except Exception as exc:
            raise HTTPException(500, f"Falha ao executar o agente {code}: {exc}")

    def _set_one(code: str, enabled: bool) -> dict:
        code = code.upper().strip()
        if code not in VALID_AGENT_CODES:
            raise HTTPException(400, f"Agente inválido. Use um de: {', '.join(sorted(VALID_AGENT_CODES))}")
        conn = db_conn()
        try:
            set_enabled(conn, code, enabled)
        finally:
            conn.close()
        return {"ok": True, "agent_code": code, "enabled": enabled}

    @app.post("/api/agents/{agent_code}/pause")
    def api_agents_pause(agent_code: str):
        return _set_one(agent_code, False)

    @app.post("/api/agents/{agent_code}/resume")
    def api_agents_resume(agent_code: str):
        return _set_one(agent_code, True)

    def _resolve_bulk_codes(payload: dict) -> list[str]:
        codes = payload.get("codes")
        if codes:
            invalid = [c.upper() for c in codes if c.upper() not in VALID_AGENT_CODES]
            if invalid:
                raise HTTPException(400, f"Agente(s) inválido(s): {', '.join(invalid)}")
            return [c.upper() for c in codes]
        layer = payload.get("layer")
        if layer:
            matched = [e["code"] for e in get_registry() if e["layer"] == layer and e["code"] in VALID_AGENT_CODES]
            if not matched:
                raise HTTPException(400, f"Nenhum agente encontrado na camada '{layer}'.")
            return matched
        return sorted(VALID_AGENT_CODES)

    @app.post("/api/agents/bulk-pause")
    def api_agents_bulk_pause(payload: dict = Body(default={})):
        codes = _resolve_bulk_codes(payload or {})
        conn = db_conn()
        try:
            n = set_enabled_bulk(conn, codes, False)
        finally:
            conn.close()
        return {"ok": True, "codes": codes, "count": n, "enabled": False}

    @app.post("/api/agents/bulk-resume")
    def api_agents_bulk_resume(payload: dict = Body(default={})):
        codes = _resolve_bulk_codes(payload or {})
        conn = db_conn()
        try:
            n = set_enabled_bulk(conn, codes, True)
        finally:
            conn.close()
        return {"ok": True, "codes": codes, "count": n, "enabled": True}
