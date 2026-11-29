"""Executa o coletor independente do PI Vision para um dia operacional."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path
from typing import Any


_RESULT_PREFIX = "PI_COLLECTION_RESULT="
_DEFAULT_TIMEOUT_SECONDS = 900
_COLLECTION_LOCK = threading.Lock()


def _tail(value: str | bytes | None, limit: int = 12000) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return (value or "")[-limit:]


def _result_record(stdout: str) -> dict[str, Any] | None:
    for line in reversed(stdout.splitlines()):
        if line.startswith(_RESULT_PREFIX):
            parsed = json.loads(line[len(_RESULT_PREFIX):])
            if isinstance(parsed, dict):
                return parsed
            return None
    return None


def collect_pi_vision(day: str) -> dict[str, Any]:
    """Collects one day through PI-only mode and returns its persistence result."""
    try:
        parsed_day = date.fromisoformat(day)
    except ValueError as exc:
        raise ValueError("Informe a data PI no formato AAAA-MM-DD.") from exc
    if parsed_day.isoformat() != day:
        raise ValueError("Informe a data PI no formato AAAA-MM-DD.")

    script = (
        Path(__file__).resolve().parents[1]
        / "AUTOMACAO_HTML"
        / "gerar_base_unica_standalone.py"
    )
    if not script.is_file():
        return {"ok": False, "error": f"Executor PI não encontrado: {script}"}

    try:
        inner_timeout = int(os.environ.get(
            "PI_COLLECTION_TIMEOUT_SECONDS",
            str(_DEFAULT_TIMEOUT_SECONDS),
        ))
    except ValueError as exc:
        raise ValueError("PI_COLLECTION_TIMEOUT_SECONDS deve ser um inteiro.") from exc
    if inner_timeout <= 0:
        raise ValueError("PI_COLLECTION_TIMEOUT_SECONDS deve ser maior que zero.")
    timeout_seconds = max(30, inner_timeout + 60)
    command = [
        sys.executable,
        str(script),
        "--operation-mode",
        "6",
        "--date-from",
        day,
        "--date-to",
        day,
        "--pi-retries",
        "0",
        "--no-dashboard",
    ]
    process_env = os.environ.copy()
    process_env["PYTHONIOENCODING"] = "utf-8"
    process_env["PYTHONUTF8"] = "1"

    if not _COLLECTION_LOCK.acquire(blocking=False):
        return {
            "ok": False,
            "day": day,
            "error": "Já existe uma coleta PI Vision em andamento.",
        }
    try:
        try:
            process = subprocess.run(
                command,
                cwd=str(script.parent),
                env=process_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "day": day,
                "error": f"Coleta PI excedeu o limite de {timeout_seconds}s.",
                "log": _tail(exc.stdout) + _tail(exc.stderr),
            }
        except OSError as exc:
            return {
                "ok": False,
                "day": day,
                "error": f"Não foi possível iniciar o coletor PI: {exc}",
            }

        stdout = process.stdout or ""
        stderr = process.stderr or ""
        log = _tail(stdout + ("\n" + stderr if stderr else ""))
        try:
            result_record = _result_record(stdout)
        except json.JSONDecodeError as exc:
            return {
                "ok": False,
                "day": day,
                "error": f"O coletor PI retornou um resumo inválido: {exc}",
                "log": log,
            }

        if result_record is None:
            return {
                "ok": False,
                "day": day,
                "returncode": process.returncode,
                "error": "O coletor PI terminou sem confirmar a persistência dos dados.",
                "log": log,
            }

        partial = result_record.get("status") == "partial"
        return {
            "ok": process.returncode == 0 and not partial,
            "partial": partial,
            "day": day,
            "returncode": process.returncode,
            "result": result_record,
            "error": (
                "Coleta parcial: revise os medidores ausentes ou com falha."
                if partial
                else "" if process.returncode == 0
                else "A coleta PI terminou com erro."
            ),
            "log": log,
        }
    finally:
        _COLLECTION_LOCK.release()
