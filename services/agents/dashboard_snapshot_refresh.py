"""
services/agents/dashboard_snapshot_refresh.py
─────────────────────────────────────────────────────────────────────────────
Rotina de suporte (fora do ciclo A→F de 60 min) que tenta regenerar
Painel_Operador/dashboard-anp-radar/src/data/dashboard-data.json executando
o pipeline já existente scripts/build_dashboard_data.py — o mesmo arquivo
lido por B1 (envelope) e B3 (calibração).

Por que é separada do ciclo principal dos agentes: esse pipeline lê pastas
configuradas em config/data-sources.json, incluindo uma árvore do OneDrive
corporativo ("...03 REPORTS\\00 - Daily Reports\\2026") que pode estar em
modo "arquivos sob demanda". Em teste manual nesta sessão (29/09/2026), a
execução travou mais de 8 minutos sem terminar — suspeita de download
síncrono de arquivos da nuvem. Rodar isso dentro do ciclo de 60 min dos
agentes arriscaria travar o ciclo inteiro; por isso roda em agenda própria,
bem mais espaçada (padrão: 1x/dia), como subprocesso com timeout — nunca
bloqueia o processo principal do servidor além do próprio timeout.

Efeito em caso de sucesso: a próxima execução de B1/B3 passa a enxergar
dados mais recentes automaticamente (nenhuma mudança nos agentes B1/B3).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from shutil import copy2

from services.agents.agent_findings_service import record_finding

AGENT_CODE = "DASHREFRESH"


def run(module_root: Path, db_conn_factory, *, timeout_seconds: int = 600) -> dict:
    """module_root = pasta Painel_Operador (mesma usada por B1/B3)."""
    app_dir = (Path(module_root) / "dashboard-anp-radar").resolve()
    script_path = app_dir / "scripts" / "build_dashboard_data.py"
    output_path = app_dir / "src" / "data" / "dashboard-data.json"

    if not script_path.exists():
        return {"agent_code": AGENT_CODE, "ok": False, "error": f"Script não encontrado: {script_path}"}

    backup_path = None
    if output_path.exists():
        backup_path = output_path.with_suffix(output_path.suffix + f".bak_{datetime.now():%Y%m%d%H%M%S}")
        copy2(output_path, backup_path)
    before_mtime = output_path.stat().st_mtime if output_path.exists() else None

    t0 = time.monotonic()
    conn = db_conn_factory()
    try:
        try:
            completed = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=str(app_dir),
                timeout=timeout_seconds,
                capture_output=True,
                text=True,
            )
        except subprocess.TimeoutExpired:
            elapsed = time.monotonic() - t0
            record_finding(
                conn,
                agent_code=AGENT_CODE,
                item_key="last_refresh",
                title=f"Regeneração do snapshot travou (timeout de {timeout_seconds}s)",
                summary=(
                    "build_dashboard_data.py não terminou dentro do tempo limite — suspeita de acesso síncrono a "
                    "arquivos do OneDrive em modo 'sob demanda'. B1/B3 continuam vigiando o snapshot anterior; "
                    "nada foi sobrescrito."
                ),
                severity="warn",
                payload={"timeout_seconds": timeout_seconds, "elapsed_seconds": elapsed},
            )
            _cleanup_backup(backup_path)
            return {"agent_code": AGENT_CODE, "ok": False, "timeout": True, "elapsed_seconds": elapsed}
        finally:
            pass

        elapsed = time.monotonic() - t0
        after_mtime = output_path.stat().st_mtime if output_path.exists() else None
        file_changed = after_mtime is not None and after_mtime != before_mtime

        if completed.returncode != 0 or not file_changed:
            record_finding(
                conn,
                agent_code=AGENT_CODE,
                item_key="last_refresh",
                title="Snapshot do Painel do Operador não foi atualizado",
                summary=(
                    f"build_dashboard_data.py terminou (code={completed.returncode}) em {elapsed:.0f}s, mas o "
                    f"arquivo {'não mudou' if not file_changed else 'mudou'}. "
                    f"stderr (fim): {(completed.stderr or 'n/d')[-1000:]}"
                ),
                severity="warn",
                payload={
                    "elapsed_seconds": elapsed,
                    "returncode": completed.returncode,
                    "stderr_tail": (completed.stderr or "")[-2000:],
                },
            )
            _cleanup_backup(backup_path)
            return {"agent_code": AGENT_CODE, "ok": False, "elapsed_seconds": elapsed, "returncode": completed.returncode}

        # Valida que o arquivo gerado é JSON íntegro antes de aceitar a troca.
        try:
            json.loads(output_path.read_text(encoding="utf-8"))
        except Exception as exc:
            if backup_path is not None and backup_path.exists():
                copy2(backup_path, output_path)
            record_finding(
                conn,
                agent_code=AGENT_CODE,
                item_key="last_refresh",
                title="Snapshot gerado estava corrompido — revertido para a versão anterior",
                summary=f"O JSON gerado não pôde ser lido ({exc}); o arquivo anterior foi restaurado automaticamente.",
                severity="error",
                payload={"elapsed_seconds": elapsed, "error": str(exc)},
            )
            _cleanup_backup(backup_path)
            return {"agent_code": AGENT_CODE, "ok": False, "reverted": True, "elapsed_seconds": elapsed}

        record_finding(
            conn,
            agent_code=AGENT_CODE,
            item_key="last_refresh",
            title=f"Snapshot do Painel do Operador atualizado ({elapsed:.0f}s)",
            summary=f"build_dashboard_data.py concluiu com sucesso em {elapsed:.0f}s. Saída: {output_path}.",
            severity="info",
            status="resolvido",
            payload={"elapsed_seconds": elapsed, "output": str(output_path)},
        )
        _cleanup_backup(backup_path)
        return {"agent_code": AGENT_CODE, "ok": True, "elapsed_seconds": elapsed, "regenerated": True}
    finally:
        conn.close()


def _cleanup_backup(backup_path: Path | None) -> None:
    if backup_path is not None and backup_path.exists():
        try:
            backup_path.unlink()
        except OSError:
            pass
