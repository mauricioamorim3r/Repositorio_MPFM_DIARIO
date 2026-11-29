"""Condições de contorno diárias por ponto de medição (MPFM).

Consolida, para cada dia e ponto de medição, as condições operacionais que
delimitam a medição: pressão, temperatura, densidades e vazões (a partir dos
dados horários curados) e as frações/velocidades/dP lidas no PI Vision. Também
confronta os valores com as faixas de referência do modelo Anexo 1 (aba
Contorno) e permite iniciar, para uma janela de datas, a coleta automática do
PI Vision dia a dia.
"""
from __future__ import annotations

import csv
import io
import re
import sqlite3
import threading
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Callable

from services.mpfm_calibration import KNOWN_METERS
from services.ops.pi_envelope_service import _quality_key, display_key

MAX_REPORT_DAYS = 366
MAX_COLLECTION_DAYS = 31

# Tag do PI Vision -> tag do ponto em measurements_active (KNOWN_METERS).
PI_TAG_TO_POINT = {
    "P2": "Riser_P2",
    "P4": "Riser_P4",
    "P5": "Riser_P5",
    "PE_2": "PE_2",
    "PE_4": "PE_4",
    "PE_EO105": "PE_EO105",
    "PW_104DA": "PW-104DA",
}

# Faixas de referência do modelo Anexo 1 (aba Contorno). Limite None = sem limite.
BOUNDARY_LIMITS: dict[str, dict[str, Any]] = {
    "pressure": {"label": "Pressão", "unit": "barg", "min": 0.0, "max": 1035.0,
                 "basis": "Faixa de pressão calibrada do MPFM"},
    "temperature": {"label": "Temperatura", "unit": "°C", "min": -30.0, "max": 121.0,
                    "basis": "Faixa de temperatura calibrada do MPFM"},
    "gvf": {"label": "GVF", "unit": "%", "min": None, "max": 95.0,
            "basis": "Calibrado até 95 % de GVF no modo multifásico padrão; acima disso o sistema entra em modo Wet Gas"},
    "wlr": {"label": "WLR / corte de água", "unit": "%", "min": 0.0, "max": 40.0,
            "basis": "Faixa aplicável para salinidade e corte de água (0–40 %)"},
    "velocity": {"label": "Velocidade de mistura", "unit": "m/s", "min": None, "max": 30.0,
                 "basis": "Avaliação de risco de erosão e vibração (30 m/s)"},
}

PI_COLUMNS: list[tuple[str, str, str]] = [
    # (chave em display_key, cabeçalho, unidade)
    ("GVF", "GVF", "%"),
    ("WVF", "WVF", "%"),
    ("WLR", "WLR", "%"),
    ("GOR", "GOR", "Sm³/Sm³"),
    ("dP Inlet", "dP entrada", "mbar"),
    ("dP Outlet", "dP saída", "mbar"),
    ("Velocity Mix", "Velocidade mistura", "m/s"),
    ("Velocity Liquid", "Velocidade líquido", "m/s"),
    ("Velocity Gas", "Velocidade gás", "m/s"),
    ("Density Mixture", "Densidade mistura", "kg/m³"),
    ("Density Gamma", "Densidade gama", "kg/m³"),
    ("Water Conductivity", "Condutividade da água", "mS/cm"),
]

_HOURLY_METRICS = {
    "pressure": "Pressão (barg)",
    "temperature": "Temperatura (°C)",
    "dens_gas": "Dens. Gás (kg/m³)",
    "dens_oil": "Dens. Óleo (kg/m³)",
    "dens_water": "Dens. Água (kg/m³)",
    "mass_total": "MPFM corr Total (t)",
    "mass_hc": "MPFM corr HC (t)",
}
_METRIC_KEY = {name: key for key, name in _HOURLY_METRICS.items()}

STATUS_OK = "CONFORME"
STATUS_OUT = "FORA DA FAIXA"
STATUS_NO_DATA = "SEM DADO"
STATUS_NO_PROD = "SEM PRODUÇÃO"
STATUS_PARTIAL = "HORAS INCOMPLETAS"
STATUS_PI_MISSING = "NÃO COLETADO"


def list_points() -> list[dict[str, str]]:
    return [dict(meter) for meter in KNOWN_METERS]


def parse_iso_day(value: str, label: str) -> date:
    text = str(value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ValueError(f"{label} inválida. Use o formato AAAA-MM-DD.")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{label} inválida. Use o formato AAAA-MM-DD.") from exc


def _window(date_from: str, date_to: str, max_days: int) -> list[date]:
    start = parse_iso_day(date_from, "Data inicial")
    end = parse_iso_day(date_to, "Data final")
    if end < start:
        raise ValueError("A data final não pode ser anterior à data inicial.")
    count = (end - start).days + 1
    if count > max_days:
        raise ValueError(f"A janela permite no máximo {max_days} dias (informado: {count}).")
    return [start + timedelta(days=i) for i in range(count)]


def _select_points(tags: list[str] | None) -> list[dict[str, str]]:
    points = list_points()
    if not tags:
        return points
    wanted = {str(t).strip() for t in tags if str(t).strip()}
    unknown = wanted - {p["tag"] for p in points}
    if unknown:
        raise ValueError(f"Ponto de medição desconhecido: {', '.join(sorted(unknown))}.")
    return [p for p in points if p["tag"] in wanted]


def _range_status(low: float | None, high: float | None, limit: dict[str, Any]) -> str:
    if low is None or high is None:
        return STATUS_NO_DATA
    lim_min, lim_max = limit.get("min"), limit.get("max")
    if (lim_min is not None and low < lim_min) or (lim_max is not None and high > lim_max):
        return STATUS_OUT
    return STATUS_OK


def _round(value: Any, digits: int = 3) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def _hourly_stats(conn: sqlite3.Connection, tags: list[str], first: str, last: str) -> dict[tuple[str, str], dict[str, dict]]:
    """Estatística por (tag, dia, métrica) das horas com valor > 0, sem duplicar horas repetidas."""
    placeholders = ",".join("?" for _ in tags)
    metrics = list(_HOURLY_METRICS.values())
    metric_ph = ",".join("?" for _ in metrics)
    rows = conn.execute(
        f"""
        SELECT tag, day_ref, metric_name,
               COUNT(*) AS hours,
               SUM(CASE WHEN v > 0 THEN 1 ELSE 0 END) AS pos_hours,
               MIN(CASE WHEN v > 0 THEN v END) AS vmin,
               AVG(CASE WHEN v > 0 THEN v END) AS vavg,
               MAX(CASE WHEN v > 0 THEN v END) AS vmax,
               SUM(v) AS vsum
        FROM (
            SELECT tag, day_ref, hour_ref, metric_name, MAX(metric_value) AS v
            FROM measurements_active
            WHERE row_kind='hourly' AND day_ref BETWEEN ? AND ?
              AND tag IN ({placeholders}) AND metric_name IN ({metric_ph})
            GROUP BY tag, day_ref, hour_ref, metric_name
        )
        GROUP BY tag, day_ref, metric_name
        """,
        [first, last, *tags, *metrics],
    ).fetchall()
    stats: dict[tuple[str, str], dict[str, dict]] = {}
    for row in rows:
        key = _METRIC_KEY.get(row["metric_name"])
        if key:
            stats.setdefault((row["tag"], row["day_ref"]), {})[key] = dict(row)
    return stats


def _pi_values(conn: sqlite3.Connection, first: str, last: str) -> dict[tuple[str, str], dict]:
    """Último valor PI do dia por ponto e variável de contorno."""
    wanted = {key for key, _, _ in PI_COLUMNS}
    rows = conn.execute(
        """
        SELECT day_ref, tag, variable_name, channel, group_name, value, quality
        FROM pi_vision_readings
        WHERE day_ref BETWEEN ? AND ?
        ORDER BY day_ref, tag, timestamp, id
        """,
        (first, last),
    ).fetchall()
    out: dict[tuple[str, str], dict] = {}
    for row in rows:
        point_tag = PI_TAG_TO_POINT.get(str(row["tag"] or "").strip())
        if not point_tag or row["value"] is None:
            continue
        key = display_key(row["variable_name"], row["channel"], row["group_name"])
        if key not in wanted:
            continue
        entry = out.setdefault((point_tag, row["day_ref"]), {"values": {}, "quality": "Good"})
        entry["values"][key] = float(row["value"])
        quality = str(row["quality"] or "Unknown")
        if _quality_key(quality) > _quality_key(entry["quality"]):
            entry["quality"] = quality
    return out


def build_boundary_conditions(
    conn: sqlite3.Connection,
    date_from: str,
    date_to: str,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    days = _window(date_from, date_to, MAX_REPORT_DAYS)
    points = _select_points(tags)
    first, last = days[0].isoformat(), days[-1].isoformat()
    hourly = _hourly_stats(conn, [p["tag"] for p in points], first, last)
    pi = _pi_values(conn, first, last)
    limits = BOUNDARY_LIMITS

    rows: list[dict[str, Any]] = []
    for day in days:
        iso = day.isoformat()
        for point in points:
            stats = hourly.get((point["tag"], iso), {})
            pi_entry = pi.get((point["tag"], iso))
            pi_vals = pi_entry["values"] if pi_entry else {}

            def stat(key: str, field: str):
                return (stats.get(key) or {}).get(field)

            hours_data = max((s["hours"] for s in stats.values() if s), default=0)
            hours_producing = int(stat("mass_total", "pos_hours") or 0)
            mass_total = stat("mass_total", "vsum")
            max_flow = stat("mass_total", "vmax")
            avg_flow = (mass_total / hours_producing) if hours_producing and mass_total else None

            statuses = {
                "pressure": _range_status(stat("pressure", "vmin"), stat("pressure", "vmax"), limits["pressure"]),
                "temperature": _range_status(stat("temperature", "vmin"), stat("temperature", "vmax"), limits["temperature"]),
            }
            for key, pi_key in (("gvf", "GVF"), ("wlr", "WLR"), ("velocity", "Velocity Mix")):
                value = pi_vals.get(pi_key)
                statuses[key] = (
                    _range_status(value, value, limits[key]) if value is not None
                    else (STATUS_NO_DATA if pi_entry else STATUS_PI_MISSING)
                )

            if STATUS_OUT in statuses.values():
                overall = STATUS_OUT
            elif not stats:
                overall = STATUS_NO_DATA
            elif hours_producing == 0:
                overall = STATUS_NO_PROD
            elif hours_data < 24:
                overall = STATUS_PARTIAL
            else:
                overall = STATUS_OK

            rows.append({
                "day": iso,
                "bank": point["bank"],
                "tag": point["tag"],
                "instrument": point["instrument"],
                "label": point["label"],
                "hours_data": hours_data,
                "hours_producing": hours_producing,
                "pressure_min": _round(stat("pressure", "vmin")),
                "pressure_avg": _round(stat("pressure", "vavg")),
                "pressure_max": _round(stat("pressure", "vmax")),
                "temperature_min": _round(stat("temperature", "vmin")),
                "temperature_avg": _round(stat("temperature", "vavg")),
                "temperature_max": _round(stat("temperature", "vmax")),
                "dens_gas_avg": _round(stat("dens_gas", "vavg")),
                "dens_oil_avg": _round(stat("dens_oil", "vavg")),
                "dens_water_avg": _round(stat("dens_water", "vavg")),
                "mass_total_corr_t": _round(mass_total),
                "mass_hc_corr_t": _round(stat("mass_hc", "vsum")),
                "flow_total_avg_th": _round(avg_flow),
                "flow_total_max_th": _round(max_flow),
                "pi_collected": bool(pi_entry),
                "pi_quality": pi_entry["quality"] if pi_entry else "",
                "pi": {key: _round(pi_vals.get(key), 4) for key, _, _ in PI_COLUMNS},
                "status_pressure": statuses["pressure"],
                "status_temperature": statuses["temperature"],
                "status_gvf": statuses["gvf"],
                "status_wlr": statuses["wlr"],
                "status_velocity": statuses["velocity"],
                "status": overall,
            })

    return {
        "date_from": first,
        "date_to": last,
        "days": len(days),
        "points": [dict(p) for p in points],
        "limits": limits,
        "pi_columns": [{"key": k, "label": label, "unit": unit} for k, label, unit in PI_COLUMNS],
        "summary": _summarize(rows, points),
        "rows": rows,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def _summarize(rows: list[dict[str, Any]], points: list[dict[str, str]]) -> list[dict[str, Any]]:
    summary = []
    for point in points:
        own = [r for r in rows if r["tag"] == point["tag"]]

        def extreme(field: str, fn):
            values = [r[field] for r in own if r[field] is not None]
            return fn(values) if values else None

        summary.append({
            "bank": point["bank"],
            "tag": point["tag"],
            "label": point["label"],
            "instrument": point["instrument"],
            "days": len(own),
            "days_with_data": sum(1 for r in own if r["hours_data"] > 0),
            "days_producing": sum(1 for r in own if r["hours_producing"] > 0),
            "days_out_of_range": sum(1 for r in own if r["status"] == STATUS_OUT),
            "days_incomplete": sum(1 for r in own if r["status"] == STATUS_PARTIAL),
            "days_pi_collected": sum(1 for r in own if r["pi_collected"]),
            "pressure_min": extreme("pressure_min", min),
            "pressure_max": extreme("pressure_max", max),
            "temperature_min": extreme("temperature_min", min),
            "temperature_max": extreme("temperature_max", max),
            "flow_total_max_th": extreme("flow_total_max_th", max),
        })
    return summary


# ── Exportação ───────────────────────────────────────────────────────────────
def _columns() -> list[tuple[str, Callable[[dict], Any]]]:
    cols: list[tuple[str, Callable[[dict], Any]]] = [
        ("Data", lambda r: r["day"]),
        ("Banco", lambda r: r["bank"]),
        ("Ponto", lambda r: r["label"]),
        ("TAG instrumento", lambda r: r["instrument"]),
        ("Horas com dado", lambda r: r["hours_data"]),
        ("Horas com produção", lambda r: r["hours_producing"]),
        ("Pressão mín. (barg)", lambda r: r["pressure_min"]),
        ("Pressão média (barg)", lambda r: r["pressure_avg"]),
        ("Pressão máx. (barg)", lambda r: r["pressure_max"]),
        ("Temperatura mín. (°C)", lambda r: r["temperature_min"]),
        ("Temperatura média (°C)", lambda r: r["temperature_avg"]),
        ("Temperatura máx. (°C)", lambda r: r["temperature_max"]),
        ("Dens. gás média (kg/m³)", lambda r: r["dens_gas_avg"]),
        ("Dens. óleo média (kg/m³)", lambda r: r["dens_oil_avg"]),
        ("Dens. água média (kg/m³)", lambda r: r["dens_water_avg"]),
        ("Massa total corr. (t/d)", lambda r: r["mass_total_corr_t"]),
        ("Massa HC corr. (t/d)", lambda r: r["mass_hc_corr_t"]),
        ("Vazão total média (t/h)", lambda r: r["flow_total_avg_th"]),
        ("Vazão total máx. (t/h)", lambda r: r["flow_total_max_th"]),
    ]
    for key, label, unit in PI_COLUMNS:
        cols.append((f"{label} PI ({unit})", lambda r, k=key: r["pi"].get(k)))
    cols += [
        ("PI coletado", lambda r: "Sim" if r["pi_collected"] else "Não"),
        ("Qualidade PI", lambda r: r["pi_quality"]),
        ("Status pressão", lambda r: r["status_pressure"]),
        ("Status temperatura", lambda r: r["status_temperature"]),
        ("Status GVF", lambda r: r["status_gvf"]),
        ("Status WLR", lambda r: r["status_wlr"]),
        ("Status velocidade", lambda r: r["status_velocity"]),
        ("Status do dia", lambda r: r["status"]),
    ]
    return cols


def export_filename(report: dict[str, Any], extension: str) -> str:
    return f"condicoes_contorno_{report['date_from']}_{report['date_to']}.{extension}"


def export_csv(report: dict[str, Any]) -> bytes:
    """CSV para Excel pt-BR: separador ';', decimal ',' e BOM UTF-8."""
    columns = _columns()
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow([name for name, _ in columns])
    for row in report["rows"]:
        values = []
        for _, getter in columns:
            value = getter(row)
            values.append("" if value is None else str(value).replace(".", ",") if isinstance(value, float) else value)
        writer.writerow(values)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def export_xlsx(report: dict[str, Any]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    header_fill = PatternFill("solid", fgColor="002060")
    header_font = Font(bold=True, color="FFFFFF")
    status_fill = {
        STATUS_OK: "E2EFDA",
        STATUS_OUT: "F8CBAD",
        STATUS_PARTIAL: "FFF2CC",
        STATUS_NO_DATA: "D9D9D9",
        STATUS_NO_PROD: "D9D9D9",
    }

    def style_header(ws, width_for=None):
        for cell in ws[1]:
            cell.fill, cell.font = header_fill, header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 42
        for index, cell in enumerate(ws[1], start=1):
            ws.column_dimensions[get_column_letter(index)].width = max(12, min(26, len(str(cell.value)) + 2))
        ws.freeze_panes = "A2"

    wb = Workbook()
    ws = wb.active
    ws.title = "Condições de contorno"
    columns = _columns()
    ws.append([name for name, _ in columns])
    status_columns = [i for i, (name, _) in enumerate(columns, start=1) if name.startswith("Status")]
    for row in report["rows"]:
        ws.append([getter(row) for _, getter in columns])
        for index in status_columns:
            cell = ws.cell(ws.max_row, index)
            color = status_fill.get(cell.value)
            if color:
                cell.fill = PatternFill("solid", fgColor=color)
    style_header(ws)
    ws.auto_filter.ref = ws.dimensions

    summary = wb.create_sheet("Resumo por ponto")
    headers = ["Banco", "Ponto", "TAG instrumento", "Dias", "Dias com dado", "Dias com produção",
               "Dias fora da faixa", "Dias com horas incompletas", "Dias com PI coletado",
               "Pressão mín. (barg)", "Pressão máx. (barg)", "Temperatura mín. (°C)",
               "Temperatura máx. (°C)", "Vazão total máx. (t/h)"]
    summary.append(headers)
    for item in report["summary"]:
        summary.append([item["bank"], item["label"], item["instrument"], item["days"], item["days_with_data"],
                        item["days_producing"], item["days_out_of_range"], item["days_incomplete"],
                        item["days_pi_collected"], item["pressure_min"], item["pressure_max"],
                        item["temperature_min"], item["temperature_max"], item["flow_total_max_th"]])
    style_header(summary)

    ref = wb.create_sheet("Faixas de referência")
    ref.append(["Variável", "Unidade", "Mínimo", "Máximo", "Base"])
    for limit in report["limits"].values():
        ref.append([limit["label"], limit["unit"], limit["min"], limit["max"], limit["basis"]])
    style_header(ref)
    ref.column_dimensions["E"].width = 70

    notes = wb.create_sheet("Notas")
    for line in (
        f"Janela: {report['date_from']} a {report['date_to']} ({report['days']} dias). Gerado em {report['generated_at']}.",
        "Pressão, temperatura, densidades e vazões: dados horários curados (measurements_active); estatísticas das horas com valor > 0.",
        "GVF, WVF, WLR, GOR, dP, velocidades, densidades e condutividade PI: último valor do dia coletado no PI Vision (Daily Control); disponível apenas nos dias coletados.",
        "Status do dia: FORA DA FAIXA > SEM DADO > SEM PRODUÇÃO > HORAS INCOMPLETAS (< 24 h) > CONFORME. 'NÃO COLETADO' indica PI Vision ainda não coletado para o dia.",
        "As faixas de referência vêm do modelo Anexo 1 (aba Contorno) e devem ser confirmadas por instrumento.",
    ):
        notes.append([line])
    notes.column_dimensions["A"].width = 140

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ── Coleta automática do PI Vision para uma janela ───────────────────────────
_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()
_MAX_JOBS_KEPT = 10


def _public_job(job: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in job.items() if not k.startswith("_")}


def _day_already_collected(conn_factory: Callable[[], sqlite3.Connection], day: str) -> bool:
    conn = conn_factory()
    try:
        return conn.execute("SELECT 1 FROM pi_vision_readings WHERE day_ref=? LIMIT 1", (day,)).fetchone() is not None
    finally:
        conn.close()


def _summarize_collection(result: dict[str, Any]) -> tuple[str, str]:
    if result.get("ok"):
        collected = result.get("result") or {}
        return "ok", f"{collected.get('rows', 0)} linha(s) coletada(s)."
    if result.get("partial"):
        return "partial", result.get("error") or "Coleta parcial."
    return "error", result.get("error") or "Falha na coleta."


def _run_job(job: dict[str, Any], conn_factory: Callable[[], sqlite3.Connection], collector: Callable[[str], dict]) -> None:
    try:
        for item in job["days"]:
            if job["_cancel"].is_set():
                item["status"], item["message"] = "cancelled", "Cancelado antes da coleta."
                continue
            item["status"] = "running"
            try:
                if not job["force"] and _day_already_collected(conn_factory, item["day"]):
                    item["status"], item["message"] = "skipped", "Dia já possui leituras PI; use 'Recoletar' para refazer."
                else:
                    item["status"], item["message"] = _summarize_collection(collector(item["day"]))
            except Exception as exc:  # o coletor roda um processo externo; qualquer falha deve ser reportada por dia
                item["status"], item["message"] = "error", str(exc)
            job["done"] += 1
        job["status"] = "cancelled" if job["_cancel"].is_set() else "done"
    except Exception as exc:
        job["status"], job["error"] = "error", str(exc)
    finally:
        job["finished_at"] = datetime.now().isoformat(timespec="seconds")


def start_collection_job(
    date_from: str,
    date_to: str,
    *,
    force: bool,
    conn_factory: Callable[[], sqlite3.Connection],
    collector: Callable[[str], dict] | None = None,
    today: date | None = None,
    run_async: bool = True,
) -> dict[str, Any]:
    days = _window(date_from, date_to, MAX_COLLECTION_DAYS)
    limit_day = today or date.today()
    if days[-1] > limit_day:
        raise ValueError("A janela de coleta não pode incluir datas futuras.")
    if collector is None:
        from services.pi_vision_collection_service import collect_pi_vision as collector

    with _JOBS_LOCK:
        if any(job["status"] == "running" for job in _JOBS.values()):
            raise RuntimeError("Já existe uma coleta de janela em andamento.")
        job = {
            "id": uuid.uuid4().hex[:12],
            "status": "running",
            "date_from": days[0].isoformat(),
            "date_to": days[-1].isoformat(),
            "force": bool(force),
            "total": len(days),
            "done": 0,
            "days": [{"day": d.isoformat(), "status": "pending", "message": ""} for d in days],
            "started_at": datetime.now().isoformat(timespec="seconds"),
            "finished_at": "",
            "error": "",
            "_cancel": threading.Event(),
        }
        _JOBS[job["id"]] = job
        for stale in sorted(_JOBS, key=lambda k: _JOBS[k]["started_at"])[:-_MAX_JOBS_KEPT]:
            if _JOBS[stale]["status"] != "running":
                del _JOBS[stale]

    if run_async:
        threading.Thread(target=_run_job, args=(job, conn_factory, collector), daemon=True, name=f"pi-window-{job['id']}").start()
    else:
        _run_job(job, conn_factory, collector)
    return _public_job(job)


def get_collection_job(job_id: str = "") -> dict[str, Any] | None:
    with _JOBS_LOCK:
        if job_id:
            job = _JOBS.get(job_id)
        else:
            job = max(_JOBS.values(), key=lambda j: j["started_at"], default=None)
        return _public_job(job) if job else None


def cancel_collection_job(job_id: str) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return None
        job["_cancel"].set()
        return _public_job(job)
