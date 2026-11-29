from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

_snapshot_lock = threading.Lock()
_snapshot: dict[str, Any] = {
    "status": "not_started",
    "started_at": "",
    "finished_at": "",
    "checks": {},
    "issues": [],
    "recoveries": [],
}


def get_startup_health_snapshot() -> dict[str, Any]:
    with _snapshot_lock:
        return json.loads(json.dumps(_snapshot, ensure_ascii=False))


class StartupHealthService:
    def __init__(
        self,
        *,
        db_conn: Callable,
        db_path: Path,
        work_dir: Path,
        upload_dir: Path,
        output_dir: Path,
        llm_probe_enabled: bool = True,
    ) -> None:
        self.db_conn = db_conn
        self.db_path = Path(db_path)
        self.work_dir = Path(work_dir)
        self.upload_dir = Path(upload_dir)
        self.output_dir = Path(output_dir)
        self.llm_probe_enabled = llm_probe_enabled
        self.report_path = self.work_dir / "startup_health.json"
        self._run_lock = threading.Lock()

    def start_background(self) -> None:
        if self._run_lock.locked():
            return
        threading.Thread(
            target=self.run,
            daemon=True,
            name="startup-health",
        ).start()

    def run(self) -> dict[str, Any]:
        if not self._run_lock.acquire(blocking=False):
            return get_startup_health_snapshot()
        started_at = self._now()
        report: dict[str, Any] = {
            "status": "checking",
            "started_at": started_at,
            "finished_at": "",
            "checks": {},
            "issues": [],
            "recoveries": [],
        }
        self._publish(report)
        try:
            self._check_database(report)
            self._check_directories(report)
            self._check_llm(report)
            failed = [
                check
                for check in report["checks"].values()
                if check.get("status") in {"error", "unavailable"}
            ]
            report["status"] = "degraded" if failed else "ok"
        except Exception as exc:
            logger.exception("Falha inesperada no autodiagnóstico de inicialização")
            report["status"] = "error"
            report["issues"].append(
                {
                    "component": "startup_health",
                    "detail": str(exc),
                    "action": "Verificar os logs da inicialização.",
                }
            )
        finally:
            report["finished_at"] = self._now()
            self._publish(report)
            self._persist(report)
            self._run_lock.release()
        return get_startup_health_snapshot()

    def _check_database(self, report: dict[str, Any]) -> None:
        required_tables = {
            "measurements_curated",
            "processing_runs",
            "ai_conversations",
            "ai_messages",
        }
        started = time.monotonic()
        try:
            conn = self.db_conn()
            try:
                conn.execute("SELECT 1").fetchone()
                existing = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                missing = sorted(required_tables - existing)
                conn.execute("BEGIN IMMEDIATE")
                conn.rollback()
            finally:
                conn.close()
            if missing:
                detail = f"Tabelas ausentes: {', '.join(missing)}"
                report["checks"]["database"] = {
                    "status": "error",
                    "detail": detail,
                    "duration_ms": self._duration_ms(started),
                }
                report["issues"].append(
                    {
                        "component": "database",
                        "detail": detail,
                        "action": "Restaurar o último backup válido ou executar as migrações.",
                    }
                )
                return
            report["checks"]["database"] = {
                "status": "ok",
                "detail": "SQLite acessível, gravável e com tabelas essenciais.",
                "path": str(self.db_path),
                "duration_ms": self._duration_ms(started),
            }
        except Exception as exc:
            report["checks"]["database"] = {
                "status": "error",
                "detail": str(exc),
                "duration_ms": self._duration_ms(started),
            }
            report["issues"].append(
                {
                    "component": "database",
                    "detail": str(exc),
                    "action": "Fechar processos concorrentes e verificar permissões do banco.",
                }
            )

    def _check_directories(self, report: dict[str, Any]) -> None:
        started = time.monotonic()
        repaired: list[str] = []
        try:
            for directory in (self.work_dir, self.upload_dir, self.output_dir):
                if not directory.exists():
                    directory.mkdir(parents=True, exist_ok=True)
                    repaired.append(str(directory))
                probe = directory / ".mpfm_startup_probe"
                probe.write_text("ok", encoding="ascii")
                probe.unlink()
            if repaired:
                report["recoveries"].append(
                    {
                        "component": "directories",
                        "detail": f"Pastas recriadas: {', '.join(repaired)}",
                    }
                )
            report["checks"]["directories"] = {
                "status": "ok",
                "detail": "Pastas operacionais disponíveis para leitura e escrita.",
                "duration_ms": self._duration_ms(started),
            }
        except Exception as exc:
            report["checks"]["directories"] = {
                "status": "error",
                "detail": str(exc),
                "duration_ms": self._duration_ms(started),
            }
            report["issues"].append(
                {
                    "component": "directories",
                    "detail": str(exc),
                    "action": "Verificar sincronização do OneDrive e permissões das pastas.",
                }
            )

    def _check_llm(self, report: dict[str, Any]) -> None:
        from services.ai_assistant import ask_ai_sync, providers_status

        started = time.monotonic()
        configured = providers_status()
        if not configured.get("gemini"):
            detail = "Chave Gemini não configurada."
            report["checks"]["llm"] = {
                "status": "unavailable",
                "configured": False,
                "online": False,
                "detail": detail,
                "duration_ms": self._duration_ms(started),
            }
            report["issues"].append(
                {
                    "component": "llm",
                    "detail": detail,
                    "action": "Configurar a chave Gemini em Assistente IA > Config.",
                }
            )
            return
        if not self.llm_probe_enabled:
            report["checks"]["llm"] = {
                "status": "configured",
                "configured": True,
                "online": None,
                "detail": "Chave configurada; teste remoto desativado.",
                "duration_ms": self._duration_ms(started),
            }
            return

        last_error = ""
        for attempt in range(1, 4):
            try:
                response = ask_ai_sync(
                    "Responda somente OK.",
                    provider="gemini",
                    max_tokens=16,
                    temperature=0,
                )
                if response.content.strip():
                    report["checks"]["llm"] = {
                        "status": "ok",
                        "configured": True,
                        "online": True,
                        "model": response.model,
                        "attempts": attempt,
                        "detail": "Gemini respondeu ao teste real de conectividade.",
                        "duration_ms": self._duration_ms(started),
                    }
                    if attempt > 1:
                        report["recoveries"].append(
                            {
                                "component": "llm",
                                "detail": f"Gemini recuperado automaticamente na tentativa {attempt}.",
                            }
                        )
                    return
            except Exception as exc:
                last_error = str(exc)
                logger.warning(
                    "Teste da LLM falhou na tentativa %s/3: %s",
                    attempt,
                    exc,
                )
                if attempt < 3:
                    time.sleep(attempt * 2)

        report["checks"]["llm"] = {
            "status": "unavailable",
            "configured": True,
            "online": False,
            "attempts": 3,
            "detail": last_error or "Gemini não respondeu.",
            "duration_ms": self._duration_ms(started),
        }
        report["issues"].append(
            {
                "component": "llm",
                "detail": last_error or "Gemini não respondeu.",
                "action": "Verificar internet, validade da chave e disponibilidade do Gemini.",
            }
        )

    def _publish(self, report: dict[str, Any]) -> None:
        global _snapshot
        with _snapshot_lock:
            _snapshot = json.loads(json.dumps(report, ensure_ascii=False))

    def _persist(self, report: dict[str, Any]) -> None:
        try:
            self.report_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.report_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(report, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.report_path)
        except Exception:
            logger.exception("Não foi possível persistir o diagnóstico de inicialização")

    @staticmethod
    def _duration_ms(started: float) -> int:
        return round((time.monotonic() - started) * 1000)

    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")
