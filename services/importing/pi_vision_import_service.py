"""
Serviço de importação de leituras PI Vision → pi_vision_readings.

Lê o arquivo Excel gerado pelo PI Vision Collector (PI_EXTRACT_TOTAL) e
persiste cada linha em pi_vision_readings, permitindo que o relatório DB
exiba dados estruturados de PI.

Formato esperado do Excel (colunas presentes no PI_EXTRACT_TOTAL):
    DataHora     — timestamp da leitura ou coleta (string ou datetime)
    Medidor      — identificador do medidor / tag
    Variavel     — nome da variável (WLR, Temperature, Pressure, etc.)
    Canal        — canal do medidor
    Grupo        — grupo (ex: "LogQualidade" = leitura de qualidade)
    Valor        — valor numérico ou estado textual da leitura

Colunas opcionais que podem vir pré-incluídas pelo coletor:
    PI Dia Coleta, PI Inicio, PI Final, PI Modo, PI Status Coleta,
    Qualidade, PI Arquivo Origem
"""
from __future__ import annotations

import math
import os
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator

# ── Constantes ────────────────────────────────────────────────────────────────
_REQUIRED_COLS = {"Medidor", "Variavel", "DataHora", "Valor"}
_PI_EXTRACT_SHEET = "PI_EXTRACT_TOTAL"
_QUALITY_GROUP = "LogQualidade"

# Colunas autorizadas para importação. Deve espelhar PI_DAILY_CONTROL_VARIABLES
# em AUTOMACAO_HTML/gerar_base_unica_standalone.py (verificado em teste).
PI_CONTOUR_VARIABLES = frozenset([
    "WLR", "WVF", "GVF", "GOR", "Temperature", "Pressure",
    "dP Inlet", "dP Outlet", "Velocity", "Water Conductivity",
    "Meter Status 1", "Meter Status 2", "Flow Calculation Warn.",
    "Calculation Mode", "Continuous Phase", "Water Conductivity Input",
    "Oil Rate", "Gas Rate", "Water Rate", "Density",
    "Stream Status", "PVT Error code", "Subsea meter Status",
    "Process Data Warn.", "PVT Warning", "Live PVT", "Water Density Input",
])

_DEFAULT_PI_EXCEL = Path(
    os.environ.get("BASE_UNICA_PI_OUTPUT", "")
    or r"C:\PI_Vision_Collector\saida_v4\Historico_V49_Geometrico.xlsx"
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _normalize_ts(val) -> str:
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(val, date):
        return datetime.combine(val, datetime.min.time()).strftime("%Y-%m-%dT%H:%M:%S")
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none"}:
        return ""
    try:
        parsed = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m-%dT%H:%M:%S")
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%dT%H:%M:%S")
        except ValueError:
            pass
    return ""


def _normalize_day(val) -> str:
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    if val is None:
        return ""
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none"}:
        return ""
    try:
        return date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    parsed_ts = _normalize_ts(s)
    return parsed_ts[:10] if parsed_ts else ""


def _day_ref(ts: str) -> str:
    return _normalize_day(ts)


def _quality(row: dict, group: str) -> str:
    if group.casefold() == _QUALITY_GROUP.casefold():
        return "Error"

    quality_label = str(row.get("Qualidade") or "").strip().upper()
    status_label = str(row.get("PI Status Coleta") or "").strip().upper()
    ranks = {"Good": 0, "Uncertain": 1, "Bad": 2, "Error": 3}

    def classify(label: str) -> str | None:
        if not label:
            return None
        if label in {"GOOD", "OK", "SUCESSO", "APROVADO", "VALID"}:
            return "Good"
        if label in {"WARNING", "WARN", "UNCERTAIN", "UNKNOWN", "DESCONHECIDO"}:
            return "Uncertain"
        if label in {"BAD", "INVALID", "RUIM"}:
            return "Bad"
        if label in {"ERROR", "ERRO", "FAIL", "FALHA"}:
            return "Error"
        return "Uncertain"

    classifications = [
        quality for quality in (classify(quality_label), classify(status_label))
        if quality is not None
    ]
    return max(classifications, key=ranks.__getitem__) if classifications else "Good"


def _float_or_none(val):
    try:
        v = float(val)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _text_or_none(val) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    return None if not text or text.lower() in {"nan", "none"} else text


def _iter_rows(excel_path: Path, sheet: str) -> Iterator[dict]:
    """Lê o Excel e itera as linhas como dicts. Requer openpyxl ou xlrd."""
    try:
        import openpyxl
    except ImportError:
        raise RuntimeError("openpyxl não instalado — execute: pip install openpyxl")
    wb = openpyxl.load_workbook(excel_path, read_only=True, data_only=True)
    try:
        if sheet not in wb.sheetnames:
            raise ValueError(f"Aba '{sheet}' não encontrada em {excel_path}")
        ws = wb[sheet]
        rows = ws.iter_rows(values_only=True)
        raw_headers = next(rows, None)
        if not raw_headers:
            raise ValueError(f"Aba '{sheet}' está vazia em {excel_path}")
        headers = [str(cell).strip() if cell is not None else "" for cell in raw_headers]
        nonempty_headers = [header for header in headers if header]
        if len(nonempty_headers) != len(set(nonempty_headers)):
            raise ValueError(f"Aba '{sheet}' contém cabeçalhos duplicados")
        missing = _REQUIRED_COLS.difference(headers)
        if missing:
            raise ValueError(
                f"Aba '{sheet}' sem colunas obrigatórias: {', '.join(sorted(missing))}"
            )
        for row in rows:
            yield {
                header: row[index]
                for index, header in enumerate(headers)
                if header
            }
    finally:
        wb.close()


def _ensure_value_text_column(db_conn: sqlite3.Connection) -> None:
    columns = {
        row[1] for row in db_conn.execute("PRAGMA table_info(pi_vision_readings)")
    }
    if not columns:
        raise RuntimeError("Tabela pi_vision_readings não existe; inicialize o schema da aplicação.")
    if "value_text" not in columns:
        db_conn.execute("ALTER TABLE pi_vision_readings ADD COLUMN value_text TEXT")


# ── Serviço principal ─────────────────────────────────────────────────────────

def import_pi_excel(
    db_conn: sqlite3.Connection,
    excel_path: str | Path | None = None,
    run_id: int | None = None,
    sheet: str = _PI_EXTRACT_SHEET,
    only_authorized_variables: bool = True,
    batch_size: int = 2000,
) -> dict:
    """
    Importa o Excel PI Vision para a tabela pi_vision_readings.

    Parâmetros
    ----------
    db_conn : sqlite3.Connection
        Conexão com o banco (mpfm_local.db).
    excel_path : path opcional
        Arquivo Excel de saída do coletor PI. Padrão: BASE_UNICA_PI_OUTPUT.
    run_id : int opcional
        ID do run de processamento para rastreabilidade.
    sheet : str
        Nome da aba no Excel. Padrão: 'PI_EXTRACT_TOTAL'.
    only_authorized_variables : bool
        Se True, importa apenas as variáveis em PI_CONTOUR_VARIABLES.
    batch_size : int
        Tamanho do batch de INSERT.

    Retorna
    -------
    dict com: inserted, updated, unchanged, skipped, source_file e elapsed_s
    """
    path = Path(excel_path) if excel_path else _DEFAULT_PI_EXCEL
    if not path.exists():
        return {"ok": False, "error": f"Arquivo não encontrado: {path}", "inserted": 0}

    if batch_size <= 0:
        raise ValueError("batch_size deve ser maior que zero")

    _ensure_value_text_column(db_conn)
    t0 = datetime.now(timezone.utc)
    cur = db_conn.cursor()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

    stats = {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
        "skipped": 0,
        "errors": 0,
        "source_file": str(path),
    }
    batch: list[tuple] = []

    def flush():
        if not batch:
            return
        for record in batch:
            run_id_value, tag, variable, channel, group, timestamp, day, value, value_text, quality, source, source_file, created_at = record
            key = (tag, variable, channel, timestamp)
            existing = cur.execute(
                """
                SELECT run_id, day_ref, value, value_text, quality, group_name, source_file
                FROM pi_vision_readings
                WHERE tag=? AND variable_name=? AND channel=? AND timestamp=?
                """,
                key,
            ).fetchone()
            if existing is None:
                stats["inserted"] += 1
            else:
                existing_values = tuple(existing)
                new_values = (
                    run_id_value, day, value, value_text, quality, group, source_file
                )
                stats["updated" if existing_values != new_values else "unchanged"] += 1
            cur.execute(
                """
                INSERT INTO pi_vision_readings
                    (run_id, tag, variable_name, channel, group_name,
                     timestamp, day_ref, value, value_text, quality, source,
                     source_file, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(tag, variable_name, channel, timestamp) DO UPDATE SET
                    run_id=excluded.run_id,
                    group_name=excluded.group_name,
                    day_ref=excluded.day_ref,
                    value=excluded.value,
                    value_text=excluded.value_text,
                    quality=excluded.quality,
                    source=excluded.source,
                    source_file=excluded.source_file
                """,
                record,
            )
        batch.clear()

    for row in _iter_rows(path, sheet):
        medidor = str(row.get("Medidor") or "").strip()
        variavel = str(row.get("Variavel") or "").strip()
        data_hora = _normalize_ts(row.get("DataHora"))
        raw_value = row.get("Valor")
        value = _float_or_none(raw_value)
        value_text = None if value is not None else _text_or_none(raw_value)

        if not medidor or not variavel or not data_hora:
            stats["skipped"] += 1
            continue

        if only_authorized_variables and variavel not in PI_CONTOUR_VARIABLES:
            stats["skipped"] += 1
            continue

        canal = str(row.get("Canal") or "").strip()
        grupo = str(row.get("Grupo") or "").strip()
        if value is None and not value_text:
            stats["skipped"] += 1
            continue

        raw_day = row.get("PI Dia Coleta")
        day = _normalize_day(raw_day)
        if raw_day not in (None, "") and not day:
            stats["skipped"] += 1
            continue
        if not day:
            day = _day_ref(data_hora)
        if not day:
            stats["skipped"] += 1
            continue

        collection_mode = str(row.get("PI Modo") or "").strip().upper()
        timestamp = f"{day}T00:00:00" if collection_mode == "DAILY_CONTROL_V5" else data_hora
        quality = _quality(row, grupo)
        source_file = (
            _text_or_none(row.get("PI Arquivo Origem"))
            or _text_or_none(row.get("SourceFile"))
            or str(path)
        )

        batch.append((
            run_id, medidor, variavel, canal, grupo,
            timestamp, day, value, value_text, quality, "pi_vision", source_file, now_iso,
        ))

        if len(batch) >= batch_size:
            flush()

    flush()
    db_conn.commit()
    elapsed = (datetime.now(timezone.utc) - t0).total_seconds()
    stats.update({"ok": True, "elapsed_s": round(elapsed, 2)})
    return stats


def import_pi_excel_auto(db_conn: sqlite3.Connection, run_id: int | None = None) -> dict:
    """Importa usando o caminho padrão (BASE_UNICA_PI_OUTPUT env var)."""
    return import_pi_excel(db_conn, excel_path=_DEFAULT_PI_EXCEL, run_id=run_id)


def pi_readings_summary(db_conn: sqlite3.Connection) -> dict:
    """Retorna resumo das leituras PI armazenadas."""
    cur = db_conn.cursor()
    total = cur.execute("SELECT COUNT(*) FROM pi_vision_readings").fetchone()[0]
    if not total:
        return {"total": 0, "tags": [], "variables": [], "date_range": None}
    tags = [r[0] for r in cur.execute(
        "SELECT DISTINCT tag FROM pi_vision_readings ORDER BY tag"
    ).fetchall()]
    variables = [r[0] for r in cur.execute(
        "SELECT DISTINCT variable_name FROM pi_vision_readings ORDER BY variable_name"
    ).fetchall()]
    date_range = cur.execute(
        "SELECT MIN(day_ref), MAX(day_ref) FROM pi_vision_readings WHERE day_ref != ''"
    ).fetchone()
    return {
        "total": total,
        "tags": tags,
        "variables": variables,
        "date_range": {"from": date_range[0], "to": date_range[1]} if date_range else None,
    }
