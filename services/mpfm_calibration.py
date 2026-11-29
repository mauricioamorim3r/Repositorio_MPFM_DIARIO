from __future__ import annotations

"""Função 3 do Engenheiro de Medição: "Realizar calibração MPFM".

Dado um medidor MPFM e uma janela de 24h (início/fim escolhidos pelo
usuário), busca os dados horários do MPFM e do separador já processados no
banco da aplicação e preenche as "zonas de pouso" de dados brutos da
planilha de calibração (aba BASE_UNICA_MES para o MPFM; abas
'separador oleo'/'separador gas'/'separador agua' para o separador), além da
janela de datas em '1-Registro_Principal'. O restante da planilha (fórmulas,
abas "2.x Metering Input", simulação PETEC, totalizações e as colunas de
comparação/status MPFM×Separador) não é tocado — já é calculado
automaticamente pelas fórmulas existentes, e as regras de decisão de
calibração ficam fora deste escopo (serão tratadas separadamente)."""

import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

CALIBRATION_ROOT = (
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "3. Registros de Operação SGM Multifasico" / "3.3 Calibração MPFM"
)
TEMPLATE_FILE = CALIBRATION_ROOT / "MPFM_Calibração_Modelo.xlsm"

# Medidores MPFM oficiais (cadastro.json / pastas monitoradas). Mantido aqui
# de forma explícita para restringir a seleção a medidores conhecidos.
KNOWN_METERS: list[dict[str, str]] = [
    {"bank": "B03", "tag": "Riser_P5", "instrument": "13FT0367", "label": "Riser P5 (Topside)"},
    {"bank": "B08", "tag": "Riser_P2", "instrument": "13FT0217", "label": "Riser P2 (Topside)"},
    {"bank": "B13", "tag": "Riser_P4", "instrument": "13FT0317", "label": "Riser P4 (Topside)"},
    {"bank": "B05", "tag": "PE_4", "instrument": "18FT1506", "label": "PE 4 (Subsea)"},
    {"bank": "B05", "tag": "PE_EO105", "instrument": "18FT1706", "label": "PE-EO105 (Subsea)"},
    {"bank": "B10", "tag": "PE_2", "instrument": "18FT0506", "label": "PE 2 (Subsea)"},
    {"bank": "B15", "tag": "PW-104DA", "instrument": "18FT1106", "label": "PW-104DA (Subsea)"},
]

# TAGs fixas do separador trifásico (únicas na planta; não variam por banco).
SEP_METER_TAGS = {"oleo": "20FT0247", "gas": "20FT0244", "agua": "20FT0251"}

# Coluna (BASE_UNICA_MES) -> metric_name em measurements_curated (row_kind='hourly').
MPFM_METRIC_COLUMNS: dict[str, str] = {
    "P": "MPFM uncorr Gás (t)",
    "Q": "MPFM uncorr Óleo (t)",
    "R": "MPFM uncorr HC (t)",
    "S": "MPFM uncorr Água (t)",
    "T": "MPFM uncorr Total (t)",
    "U": "MPFM corr Gás (t)",
    "V": "MPFM corr Óleo (t)",
    "W": "MPFM corr HC (t)",
    "X": "MPFM corr Água (t)",
    "Y": "MPFM corr Total (t)",
    "Z": "PVT mass Gás (t)",
    "AA": "PVT mass Óleo (t)",
    "AC": "PVT mass Água (t)",
    "AE": "PVT vol Gás (Sm³)",
    "AF": "PVT vol Óleo (m³)",
    "AH": "PVT vol Água (m³)",
    "AJ": "PVT @20 mass Gás (t)",
    "AK": "PVT @20 mass Óleo (t)",
    "AM": "PVT @20 mass Água (t)",
    "AO": "PVT @20 vol Gás (Sm³)",
    "AP": "PVT @20 vol Óleo (m³)",
    "AR": "PVT @20 vol Água (m³)",
    "AT": "Pressão (barg)",
    "AU": "Temperatura (°C)",
    "AV": "Dens. Gás (kg/m³)",
    "AW": "Dens. Óleo (kg/m³)",
    "AX": "Dens. Água (kg/m³)",
}

# Colunas do separador (linha 4 em diante dos blocos diários) -> metric_name
# em measurements_active (row_kind='sep_oleo_detail'/'sep_gas_detail'/'sep_agua_detail').
SEP_OLEO_COLUMNS = {
    "D": "Pressure_kPa", "E": "Pressure_barg", "F": "Temperature_degC", "G": "SD_kg_sm3",
    "H": "MD_kg_m3", "I": "IV_m3", "J": "GV_m3", "K": "GSV_sm3", "L": "Mass_ton",
    "M": "NSV_sm3", "N": "BSW_pct", "O": "CPL", "P": "CTL",
}
SEP_GAS_COLUMNS = {
    "D": "Pressure_kPa_g", "E": "Temperature_degC", "F": "SD_kg_sm3", "G": "DT_kg_m3",
    "H": "GrVol_m3", "I": "StVol_m3", "J": "Mass_t", "K": "Energy_GJ",
    "L": "DiffPress_kPa", "M": "Flowtime_min",
}
SEP_AGUA_COLUMNS = {
    "D": "Pressure_kPa", "E": "Temperature_degC", "F": "SD_kg_sm3", "G": "MD_kg_m3",
    "H": "IV_m3", "I": "GV_m3", "J": "GSV_sm3", "K": "Mass_ton",
    "L": "NSV_sm3", "M": "BSW_pct", "N": "CPL", "O": "CTL",
}

# Posições (header_row, data_start_row) dos dois blocos diários já
# preparados no modelo, por aba. Confirmado por inspeção direta do arquivo
# modelo: o bloco 1 é "Data:" -> "DAY" -> 24h de dados (offset +2), mas o
# bloco 2 tem uma linha extra de cabeçalho repetido entre "Data:" e "DAY"
# (offset +3). Uma janela de 24h que não começa à meia-noite toca 2 dias
# calendário, e cada um usa um bloco fixo (o 1º dia sempre no bloco 1, o
# 2º dia sempre no bloco 2) — as fórmulas das abas "2.x Metering Input"
# já sabem escolher a hora certa dentro de cada bloco.
SEP_BLOCK_POSITIONS: dict[str, list[tuple[int, int]]] = {
    "separador oleo": [(2, 4), (36, 39)],
    "separador gas": [(2, 4), (33, 36)],
    "separador agua": [(2, 4), (30, 33)],
}

_MONTH_ABBR_PT = {
    1: "JAN", 2: "FEV", 3: "MAR", 4: "ABR", 5: "MAI", 6: "JUN",
    7: "JUL", 8: "AGO", 9: "SET", 10: "OUT", 11: "NOV", 12: "DEZ",
}


def find_meter(bank: str, tag: str) -> dict[str, str] | None:
    for meter in KNOWN_METERS:
        if meter["bank"] == bank and meter["tag"] == tag:
            return meter
    return None


def _dash_instrument(instrument: str) -> str:
    match = re.match(r"^(\d+)([A-Za-z]+)(\d+)$", instrument or "")
    if not match:
        return instrument
    return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"


def _label_for_meter(meter: dict[str, str]) -> str:
    tag = meter["tag"]
    if tag.startswith("Riser_"):
        display = tag.replace("_", " ")
        return f"{display} - {_dash_instrument(meter['instrument'])}"
    display = tag.replace("_", "-")
    return f"Poço {display} - {_dash_instrument(meter['instrument'])}"


def _sum2(a: float | None, b: float | None) -> float | None:
    if a is None or b is None:
        return None
    return a + b


def _fetch_mpfm_hours(db_conn, bank: str, tag: str, hours: list[datetime]) -> dict[datetime, dict[str, float]]:
    conn = db_conn()
    day_refs = sorted({h.strftime("%Y-%m-%d") for h in hours})
    placeholders = ",".join("?" for _ in day_refs)
    try:
        rows = conn.execute(
            f"""
            SELECT day_ref, hour_ref, metric_name, metric_value
            FROM measurements_curated
            WHERE row_kind='hourly' AND bank=? AND tag=? AND day_ref IN ({placeholders})
            """,
            (bank, tag, *day_refs),
        ).fetchall()
    finally:
        conn.close()
    result: dict[datetime, dict[str, float]] = {}
    for day_ref, hour_ref, metric_name, metric_value in rows:
        if hour_ref is None:
            continue
        try:
            hour_dt = datetime.strptime(day_ref, "%Y-%m-%d") + timedelta(hours=int(hour_ref))
        except Exception:
            continue
        result.setdefault(hour_dt, {})[metric_name] = metric_value
    return result


def _fetch_sep_hours(db_conn, row_kind: str, day_refs: list[str]) -> dict[str, dict[int, dict[str, float]]]:
    conn = db_conn()
    placeholders = ",".join("?" for _ in day_refs)
    try:
        rows = conn.execute(
            f"""
            SELECT day_ref, hour_ref, metric_name, metric_value
            FROM measurements_active
            WHERE row_kind=? AND bank='SEP' AND COALESCE(is_official,1)=1 AND day_ref IN ({placeholders})
            """,
            (row_kind, *day_refs),
        ).fetchall()
    finally:
        conn.close()
    result: dict[str, dict[int, dict[str, float]]] = {}
    for day_ref, hour_ref, metric_name, metric_value in rows:
        if hour_ref is None:
            continue
        result.setdefault(day_ref, {}).setdefault(int(hour_ref), {})[metric_name] = metric_value
    return result


def _write_sep_block(
    ws,
    header_row: int,
    data_start_row: int,
    day_ref: str,
    sep_tag: str,
    hour_values: dict[int, dict[str, float]],
    column_map: dict[str, str],
) -> int:
    """Escreve um bloco diário de 24h a partir de `header_row` (linha do
    rótulo "Data: ...") com dados iniciando em `data_start_row` (os dois
    blocos já preparados no modelo têm deslocamentos diferentes entre si —
    ver SEP_BLOCK_POSITIONS). Convenção confirmada por inspeção direta do
    banco (measurements_active): hour_ref vai de 1 a 24 para CADA dia (nunca
    0) — o "block-hour" 1..24 da planilha corresponde diretamente a
    hour_ref 1..24 do MESMO dia (sem precisar de dado do dia seguinte).
    Retorna a quantidade de horas sem dado na base."""
    ws[f"C{header_row}"] = f"Data: {day_ref}  |  TAG: {sep_tag}  |  Meter ID: {sep_tag}"
    missing = 0
    for block_hour in range(1, 25):
        row = data_start_row + (block_hour - 1)
        values = hour_values.get(block_hour, {})
        ws[f"C{row}"] = block_hour
        if not values:
            missing += 1
        for col, metric_name in column_map.items():
            ws[f"{col}{row}"] = values.get(metric_name)
    return missing


def _fill_sep_sheet(
    wb,
    sheet_name: str,
    sep_tag: str,
    day_refs_to_write: list[str],
    hour_data_by_day: dict[str, dict[int, dict[str, float]]],
    column_map: dict[str, str],
) -> int:
    """Preenche 1 ou 2 blocos diários (conforme a janela toque 1 ou 2 dias
    calendário) de uma aba do separador. O 1º dia da janela sempre vai no
    bloco 1 (linhas fixas do modelo); o 2º dia (se houver) sempre no bloco 2."""
    ws = wb[sheet_name]
    positions = SEP_BLOCK_POSITIONS[sheet_name]
    missing_total = 0
    for i, day_ref in enumerate(day_refs_to_write[:2]):
        header_row, data_start_row = positions[i]
        missing_total += _write_sep_block(
            ws, header_row, data_start_row, day_ref, sep_tag,
            hour_data_by_day.get(day_ref, {}), column_map,
        )
    return missing_total



def build_calibration_workbook(db_conn, bank: str, tag: str, start_dt: datetime) -> dict[str, Any]:
    """Gera uma cópia da planilha de calibração preenchida com os dados
    horários de MPFM e separador para a janela de 24h iniciando em
    `start_dt` (qualquer hora cheia, não precisa ser meia-noite). Não
    sobrescreve o modelo; sempre salva em um arquivo novo."""
    meter = find_meter(bank, tag)
    if meter is None:
        raise ValueError(f"Medidor não reconhecido: bank={bank} tag={tag}. Use um dos medidores cadastrados.")
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Planilha modelo não encontrada: {TEMPLATE_FILE}")

    original_start = start_dt
    start_dt = start_dt.replace(minute=0, second=0, microsecond=0)

    hours = [start_dt + timedelta(hours=i) for i in range(24)]
    end_dt = hours[-1] + timedelta(hours=1)
    day_refs = sorted({h.strftime("%Y-%m-%d") for h in hours})
    crosses_midnight = len(day_refs) > 1

    mpfm_data = _fetch_mpfm_hours(db_conn, bank, tag, hours)
    missing_mpfm_hours = [h.strftime("%Y-%m-%d %H:%M") for h in hours if h not in mpfm_data]

    # Cada dia calendário tocado pela janela já cobre hour_ref 1-24 por si só
    # (ver _write_sep_block) — não é preciso buscar dias adicionais.
    sep_oleo = _fetch_sep_hours(db_conn, "sep_oleo_detail", day_refs)
    sep_gas = _fetch_sep_hours(db_conn, "sep_gas_detail", day_refs)
    sep_agua = _fetch_sep_hours(db_conn, "sep_agua_detail", day_refs)

    warnings: list[str] = []
    if original_start != start_dt:
        warnings.append(
            f"O início informado ({original_start.strftime('%Y-%m-%d %H:%M:%S')}) foi ajustado para hora cheia "
            f"({start_dt.strftime('%Y-%m-%d %H:%M')}) — a planilha trabalha com dados horários, não por minuto."
        )

    tag_folder = meter["tag"].replace("_", "-")
    month_folder = f"Verificacao_{_MONTH_ABBR_PT.get(start_dt.month, start_dt.strftime('%b').upper())}{start_dt.strftime('%y')}"
    out_dir = CALIBRATION_ROOT / tag_folder / month_folder
    out_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"MPFM_Calibração_{tag_folder}_{start_dt.strftime('%Y%m%d_%H%M')}"
    out_file = out_dir / f"{base_name}.xlsm"
    attempt = 1
    while out_file.exists():
        attempt += 1
        out_file = out_dir / f"{base_name}_v{attempt}.xlsm"
    shutil.copy2(TEMPLATE_FILE, out_file)

    from openpyxl import load_workbook

    wb = load_workbook(out_file, keep_vba=True)
    try:
        ws_main = wb["1-Registro_Principal"]
        ws_main["D24"] = start_dt
        ws_main["D25"] = end_dt
        ws_main["B15"] = _dash_instrument(meter["instrument"])
        ws_main["D17"] = _label_for_meter(meter)

        ws_base = wb["BASE_UNICA_MES"]
        tipo = "Topside" if meter["tag"].startswith("Riser_") else "Subsea"
        for i, hour_dt in enumerate(hours):
            row = 2 + i
            values = mpfm_data.get(hour_dt, {})
            ws_base[f"B{row}"] = hour_dt.date()
            ws_base[f"C{row}"] = hour_dt.strftime("%H:%M:%S")
            ws_base[f"D{row}"] = "Hourly"
            ws_base[f"E{row}"] = "MPFM"
            ws_base[f"I{row}"] = bank
            ws_base[f"K{row}"] = tipo
            ws_base[f"L{row}"] = tag
            ws_base[f"M{row}"] = tag
            ws_base[f"N{row}"] = meter["instrument"]
            for col, metric_name in MPFM_METRIC_COLUMNS.items():
                ws_base[f"{col}{row}"] = values.get(metric_name)
            hc_mass = _sum2(values.get("PVT mass Gás (t)"), values.get("PVT mass Óleo (t)"))
            ws_base[f"AB{row}"] = hc_mass
            ws_base[f"AD{row}"] = _sum2(hc_mass, values.get("PVT mass Água (t)"))
            hc_vol = _sum2(values.get("PVT vol Gás (Sm³)"), values.get("PVT vol Óleo (m³)"))
            ws_base[f"AG{row}"] = hc_vol
            ws_base[f"AI{row}"] = _sum2(hc_vol, values.get("PVT vol Água (m³)"))
            hc20_mass = _sum2(values.get("PVT @20 mass Gás (t)"), values.get("PVT @20 mass Óleo (t)"))
            ws_base[f"AL{row}"] = hc20_mass
            ws_base[f"AN{row}"] = _sum2(hc20_mass, values.get("PVT @20 mass Água (t)"))
            hc20_vol = _sum2(values.get("PVT @20 vol Gás (Sm³)"), values.get("PVT @20 vol Óleo (m³)"))
            ws_base[f"AQ{row}"] = hc20_vol
            ws_base[f"AS{row}"] = _sum2(hc20_vol, values.get("PVT @20 vol Água (m³)"))

        missing_sep = {
            "oleo": _fill_sep_sheet(wb, "separador oleo", SEP_METER_TAGS["oleo"], day_refs, sep_oleo, SEP_OLEO_COLUMNS),
            "gas": _fill_sep_sheet(wb, "separador gas", SEP_METER_TAGS["gas"], day_refs, sep_gas, SEP_GAS_COLUMNS),
            "agua": _fill_sep_sheet(wb, "separador agua", SEP_METER_TAGS["agua"], day_refs, sep_agua, SEP_AGUA_COLUMNS),
        }

        wb.save(out_file)
    finally:
        wb.close()

    if missing_mpfm_hours:
        warnings.append(f"{len(missing_mpfm_hours)} hora(s) sem dado MPFM oficial no banco: {', '.join(missing_mpfm_hours[:6])}{'...' if len(missing_mpfm_hours) > 6 else ''}")
    for fluid, count in missing_sep.items():
        if count:
            warnings.append(f"{count} hora(s) sem dado do separador ({fluid}) em {' e '.join(day_refs)}.")

    return {
        "ok": True,
        "file_path": str(out_file),
        "file_name": out_file.name,
        "meter": meter,
        "window_start": start_dt.isoformat(timespec="minutes"),
        "window_end": end_dt.isoformat(timespec="minutes"),
        "days": day_refs,
        "crosses_midnight": crosses_midnight,
        "mpfm_hours_found": 24 - len(missing_mpfm_hours),
        "sep_hours_missing": missing_sep,
        "warnings": warnings,
    }
