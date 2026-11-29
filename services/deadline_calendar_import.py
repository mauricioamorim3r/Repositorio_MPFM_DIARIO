"""Importação de eventos do Calendário Regulatório Bacalhau (arquivo HTML autônomo)
para a tabela `deadline_items`, unificando a gestão de prazos na tela #prazos do app.

O calendário HTML (ferramenta "bc-*") guarda seus eventos num array JS
`const initialEvents = [...]` embutido no próprio arquivo e persiste edições no
localStorage do navegador de quem abre — por isso não centraliza nada entre
pessoas. Este módulo extrai esse array e grava cada evento como um prazo no
banco compartilhado do app, permitindo reimportar (uma nova exportação/"Publicar
HTML" do calendário) sem duplicar registros: o casamento é feito por
(source_file, source_ref), igual ao importador de Excel RANP 44.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app_config import WORK_DIR

DEFAULT_CALENDAR_HTML_PATH = WORK_DIR / "calendario_regulatorio" / "Calendario_Regulatorio_Bacalhau_2026-2028.html"

# Fonte lógica fixa (não o caminho físico do arquivo) para que reimportações a
# partir de um novo export/"Publicar HTML" (nome de arquivo sempre diferente)
# continuem casando com os mesmos registros já existentes.
CALENDAR_SOURCE_FILE = "calendario_regulatorio_bacalhau"

# Status do calendário que representam evento já concluído/registrado
# (mesmo critério usado pela função isClosedEvent() do próprio calendário HTML),
# acrescido de "Marco registrado": marcos regulatórios (ex.: "Autorização ANP /
# Marco Zero") já aconteceram e são referência histórica, não pendência — sem
# isso apareceriam como "Atrasado" indefinidamente no painel de prazos.
CLOSED_STATUSES = {"Atendida", "ATENDIDO", "Aprovada", "Protocolada", "Encerrada", "N.A.", "Marco registrado"}

_EVENTS_BLOCK_RE = re.compile(r"const\s+initialEvents\s*=\s*(\[.*?\n\]);", re.DOTALL)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def extract_events(html_text: str) -> list[dict]:
    match = _EVENTS_BLOCK_RE.search(html_text)
    if not match:
        raise ValueError("Bloco 'const initialEvents = [...]' não encontrado no arquivo do calendário.")
    try:
        events = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Falha ao interpretar os eventos do calendário: {exc}") from exc
    if not isinstance(events, list):
        raise ValueError("Estrutura de eventos do calendário inesperada (esperava uma lista).")
    return events


def _notes(*parts: str) -> str:
    return " | ".join(part for part in (_text(p) for p in parts) if part)


def _base_item(source_ref: str, **overrides) -> dict:
    item = {
        "subject": "",
        "category": "Calendário Regulatório",
        "start_date": "",
        "due_date": "",
        "periodicity": "custom",
        "periodicity_days": 0,
        "notes": "",
        "icon": "deadlines",
        "source_ref": source_ref,
        "source_file": CALENDAR_SOURCE_FILE,
        "norm_ref": "",
        "evidence_required": "",
        "responsible_area": "",
        "trigger_event": "",
        "risk_level": "",
        "recommended_action": "",
        "completion_date": "",
        "source_status": "",
    }
    item.update(overrides)
    return item


def _event_to_item(event: dict) -> dict | None:
    event_id = _text(event.get("id"))
    name = _text(event.get("name"))
    if not event_id or not name:
        return None

    system = _text(event.get("system"))
    tag = _text(event.get("tag"))
    status = _text(event.get("status"))
    event_type = _text(event.get("type")) or "Outro"

    # A data legal/original (quando existe) prevalece sobre a data operacional
    # ajustada (ex.: antecipada por cair em fim de semana), pois é ela que
    # define o prazo regulatório real para efeito de contagem de atraso.
    due_date = _text(event.get("originalDate")) or _text(event.get("date"))

    is_closed = status in CLOSED_STATUSES
    completion_date = _text(event.get("date")) if is_closed else ""

    subject = name if (not system or system in name) else f"{system} — {name}"

    moved_note = ""
    if event.get("originalModified") and _text(event.get("previousDate")):
        moved_at = _text(event.get("movedAt"))[:10]
        moved_note = f"Reagendado de {_text(event.get('previousDate'))}" + (f" (em {moved_at})." if moved_at else ".")

    event_code = _text(event.get("eventCode"))
    stage = _text(event.get("stage"))
    trigger_event = " · ".join(part for part in (event_code, stage) if part and part.upper() != "NA")

    return _base_item(
        f"calendar:{event_id}",
        subject=subject,
        category=f"Calendário Regulatório · {event_type}",
        due_date=due_date,
        norm_ref=_text(event.get("source")),
        evidence_required=_text(event.get("evidence")),
        responsible_area=_text(event.get("owner")),
        trigger_event=trigger_event,
        risk_level=_text(event.get("priority")),
        recommended_action=_text(event.get("action")),
        completion_date=completion_date,
        source_status=status,
        notes=_notes(
            f"TAG: {tag}" if tag else "",
            f"Sistema: {system}" if system and system not in subject else "",
            _text(event.get("justification")),
            moved_note,
        ),
    )


def build_calendar_deadline_items(html_path: str | Path | None = None) -> tuple[list[dict], dict]:
    path = Path(html_path or DEFAULT_CALENDAR_HTML_PATH)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    html_text = path.read_text(encoding="utf-8")
    events = extract_events(html_text)

    items: list[dict] = []
    skipped: list[str] = []
    for event in events:
        item = _event_to_item(event)
        if item is None:
            skipped.append(_text(event.get("id")) or "(sem id)")
            continue
        items.append(item)

    summary = {
        "path": str(path),
        "events_found": len(events),
        "items_built": len(items),
        "skipped": skipped,
        "by_category": {},
    }
    for item in items:
        category = item.get("category") or "Sem categoria"
        summary["by_category"][category] = summary["by_category"].get(category, 0) + 1
    return items, summary


def import_calendar_deadlines(db_conn, html_path: str | Path | None = None, dry_run: bool = False) -> dict:
    items, summary = build_calendar_deadline_items(html_path)
    if dry_run:
        return {**summary, "dry_run": True, "inserted": 0, "updated": 0, "examples": items[:5]}

    conn = db_conn()
    cur = conn.cursor()
    now = datetime.now().isoformat(timespec="seconds")
    inserted = 0
    updated = 0
    for item in items:
        existing = cur.execute(
            """
            SELECT id FROM deadline_items
            WHERE source_file=? AND source_ref=? AND COALESCE(is_active,1)=1
            """,
            (item["source_file"], item["source_ref"]),
        ).fetchone()
        vals = (
            item["subject"],
            item["category"],
            item["start_date"],
            item["due_date"],
            item["periodicity"],
            int(item["periodicity_days"] or 0),
            item["notes"],
            item["icon"],
            item["source_ref"],
            item["source_file"],
            item["norm_ref"],
            item["evidence_required"],
            item["responsible_area"],
            item["trigger_event"],
            item["risk_level"],
            item["recommended_action"],
            item["completion_date"],
            item["source_status"],
        )
        if existing:
            cur.execute(
                """
                UPDATE deadline_items
                SET subject=?, category=?, start_date=?, due_date=?, periodicity=?, periodicity_days=?,
                    notes=?, icon=?, source_ref=?, source_file=?, norm_ref=?, evidence_required=?,
                    responsible_area=?, trigger_event=?, risk_level=?, recommended_action=?,
                    completion_date=?, source_status=?, updated_at=?
                WHERE id=?
                """,
                vals + (now, existing["id"]),
            )
            updated += 1
        else:
            cur.execute(
                """
                INSERT INTO deadline_items(
                    subject, category, start_date, due_date, periodicity, periodicity_days,
                    notes, icon, source_ref, source_file, norm_ref, evidence_required,
                    responsible_area, trigger_event, risk_level, recommended_action,
                    completion_date, source_status, is_active, created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?)
                """,
                vals + (now, now),
            )
            inserted += 1
    conn.commit()
    conn.close()
    return {**summary, "dry_run": False, "inserted": inserted, "updated": updated}
