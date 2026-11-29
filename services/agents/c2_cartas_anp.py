"""
services/agents/c2_cartas_anp.py
─────────────────────────────────────────────────────────────────────────────
Agente C2 — Cartas e Ofícios ANP (nível N1: observa e alerta).

Decisão registrada nesta sessão: em vez de depender do snapshot Excel
estático (dashboard-data.json, bloco "cartasAnp", parado há meses), lê
diretamente as pastas reais sincronizadas via OneDrive a partir do
SharePoint do time (site "DPBFPSOBacalhau-Metering", biblioteca
"02 MULTIPHASE MANAGEMENT SYSTEM\\1. Documentos ANP"), confirmadas nesta
sessão como muito mais atuais (arquivos de até um dia antes do teste).

Escopo desta primeira versão: apenas LISTAGEM de arquivos/pastas (nome,
data de modificação) — nenhuma leitura de conteúdo de PDF/DOCX/HTML, nenhuma
IA envolvida. Detecta, em "02 Ofícios Recebidos MPFM":
  - Itens modificados recentemente (possível novo ofício/despacho aguardando
    triagem humana).
  - Itens cujo nome sugere alto risco regulatório (auto de infração,
    notificação, multa) — sempre marcados com severidade alta,
    independente da idade.

Os caminhos são específicos de cada instalação/máquina (pasta sincronizada
do OneDrive do usuário) — configuráveis via MPFM_CARTAS_ANP_RECEBIDOS_DIR e
MPFM_CARTAS_ANP_ENVIADAS_DIR. Os valores abaixo são apenas o fallback já
confirmado nesta sessão, não uma convenção genérica do produto.

Marcar um achado como tratado é manual: o humano atualiza o item via
PUT /api/methodology-flow/items/{id} (rota já existente) — este agente
nunca decide sozinho que uma carta foi respondida, e nunca resolve um
achado sozinho por ele ter "envelhecido" (evita esconder pendência real
sem revisão humana).

Pergunta que responde: "Chegou alguma carta/ofício novo da ANP que ainda
não foi triado?"
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from services.agents.agent_findings_service import record_finding

DEFAULT_RECEBIDOS_DIR = str(
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "1. Documentos ANP" / "02 Ofícios Recebidos MPFM"
)
DEFAULT_ENVIADAS_DIR = str(
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "1. Documentos ANP" / "01 Cartas Enviadas MPFM"
)

_IGNORED_NAMES = {"desktop.ini", "thumbs.db"}
_HIGH_RISK_KEYWORDS = ("auto de infra", "notifica", "multa", "auto de constata")
NEW_WINDOW_DAYS = 30


def _sanitize_key(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name).strip("_")[:120]


def _latest_mtime(path: Path) -> float:
    """Para pastas, usa o mtime mais recente entre a própria pasta e seus
    arquivos de primeiro nível (sem recursão profunda, para não esbarrar em
    subpastas do OneDrive ainda não materializadas localmente)."""
    latest = path.stat().st_mtime
    if path.is_dir():
        try:
            for child in path.iterdir():
                if child.name.lower() in _IGNORED_NAMES:
                    continue
                try:
                    latest = max(latest, child.stat().st_mtime)
                except OSError:
                    continue
        except OSError:
            pass
    return latest


def _report_source_problem(db_conn_factory, item_key: str, title: str, summary: str, path: Path) -> dict:
    conn = db_conn_factory()
    try:
        return record_finding(
            conn,
            agent_code="C2",
            item_key=item_key,
            title=title,
            summary=summary,
            severity="warn",
            payload={"path": str(path)},
        )
    finally:
        conn.close()


def run(db_conn_factory, *, new_window_days: int = NEW_WINDOW_DAYS) -> dict:
    recebidos_path = Path(os.getenv("MPFM_CARTAS_ANP_RECEBIDOS_DIR", "") or DEFAULT_RECEBIDOS_DIR)
    enviadas_path = Path(os.getenv("MPFM_CARTAS_ANP_ENVIADAS_DIR", "") or DEFAULT_ENVIADAS_DIR)

    if not recebidos_path.exists():
        finding = _report_source_problem(
            db_conn_factory,
            "source_missing",
            "Pasta de Ofícios Recebidos ANP não encontrada",
            f"Caminho configurado não existe: {recebidos_path}. Ajuste MPFM_CARTAS_ANP_RECEBIDOS_DIR no .env.",
            recebidos_path,
        )
        return {"agent_code": "C2", "error": "source_missing", "findings": [finding]}

    now = datetime.now().timestamp()
    try:
        items = [entry for entry in sorted(recebidos_path.iterdir()) if entry.name.lower() not in _IGNORED_NAMES]
    except OSError as exc:
        finding = _report_source_problem(
            db_conn_factory,
            "source_error",
            "Falha ao listar Ofícios Recebidos ANP",
            str(exc),
            recebidos_path,
        )
        return {"agent_code": "C2", "error": "source_error", "findings": [finding]}

    conn = db_conn_factory()
    findings = []
    try:
        for entry in items:
            mtime = _latest_mtime(entry)
            age_days = (now - mtime) / 86400.0
            name_lower = entry.name.lower()
            is_high_risk = any(keyword in name_lower for keyword in _HIGH_RISK_KEYWORDS)
            is_recent = age_days <= new_window_days

            if not (is_high_risk or is_recent):
                continue  # itens antigos e sem risco aparente não geram achado novo

            severity = "error" if is_high_risk else "warn"
            item_key = f"recebido|{_sanitize_key(entry.name)}"
            findings.append(
                record_finding(
                    conn,
                    agent_code="C2",
                    item_key=item_key,
                    title=(
                        f"Possível não conformidade ANP: {entry.name}"
                        if is_high_risk
                        else f"Ofício/despacho ANP recente: {entry.name}"
                    ),
                    summary=(
                        f"Última modificação há {age_days:.0f} dia(s), em {recebidos_path}. "
                        + ("Nome sugere auto de infração/notificação — priorizar triagem. " if is_high_risk else "")
                        + "Marque como tratado via PUT /api/methodology-flow/items/{id} após revisar."
                    ),
                    severity=severity,
                    payload={
                        "name": entry.name,
                        "is_dir": entry.is_dir(),
                        "age_days": round(age_days, 1),
                        "high_risk": is_high_risk,
                        "path": str(entry),
                    },
                )
            )

        enviadas_count = None
        if enviadas_path.exists():
            try:
                enviadas_count = sum(1 for e in enviadas_path.iterdir() if e.name.lower() not in _IGNORED_NAMES)
            except OSError:
                enviadas_count = None
    finally:
        conn.close()

    return {
        "agent_code": "C2",
        "recebidos_checked": len(items),
        "enviadas_top_level_count": enviadas_count,
        "open_findings": len(findings),
        "findings": findings,
    }
