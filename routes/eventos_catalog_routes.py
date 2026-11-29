from __future__ import annotations

from fastapi import HTTPException, Request

from repositories.eventos_catalog_repository import EventosChangeLogCatalogRepository
from services.eventos_catalog_service import DEFAULT_EVENTOS_BASE_DIR, scan_change_log_catalog


def register_eventos_catalog_routes(app, ctx: dict) -> None:
    db_conn = ctx["db_conn"]
    repo = EventosChangeLogCatalogRepository(db_conn)

    @app.get("/api/eventos-catalog")
    def api_eventos_catalog_list(month: str = ""):
        return {"rows": repo.list_entries(month), "summary": repo.summary()}

    @app.post("/api/eventos-catalog/scan")
    async def api_eventos_catalog_scan(request: Request):
        body = {}
        if request.headers.get("content-type", "").startswith("application/json"):
            body = await request.json()
        base_dir = str((body or {}).get("base_dir") or DEFAULT_EVENTOS_BASE_DIR).strip()
        year = str((body or {}).get("year") or "").strip()
        try:
            result = scan_change_log_catalog(base_dir, repo, year=year)
        except Exception as exc:
            raise HTTPException(400, f"Falha ao varrer pasta de eventos: {exc}") from exc
        return result
