from __future__ import annotations

"""Função 4 (extensão) do Engenheiro de Medição: "Gerar planilha de
Avaliação de Desempenho / Monitoramento".

Igual em espírito à Função 3 (calibração): dado um medidor MPFM e uma
janela de 24h, busca os dados horários de MPFM e separador já processados
no banco e preenche APENAS as abas "MPFM", "separador oleo", "separador
gas" e "separador agua" de uma cópia nova do modelo de Avaliação de
Desempenho — nunca o arquivo original. O restante da planilha (abas
"MPFM backup"/"separador oleo backup", "1-Registro_Principal" fora da
janela, "2.x Metering Input", simulação PETEC, totalizações e o restante
das fórmulas) não é tocado.

Estrutura confirmada por inspeção direta do arquivo real
'MPFM_Desempenho_PE_4_SET26 - janela2.xlsm' (fornecido pelo usuário):
- Aba 'MPFM': cabeçalho na linha 1 (32 colunas), 24 linhas de dado bruto
  (linhas 2-25), uma por hora, na ORDEM REAL da janela (sem alinhamento a
  dia calendário). A coluna 'Hora' usa a convenção 1-24, onde hour_ref=0 é
  mostrado como 24 (mantendo a MESMA data real daquele hour_ref — ao
  contrário da aba de separador do modelo de calibração, aqui não há
  deslocamento de dia).
- Abas 'separador oleo/gas/agua': linha 1 = rótulo "Data: ... | TAG: ...",
  linha 2 = cabeçalho, linha 3 = fórmula "=AVERAGE(...)" (não tocar),
  linhas 4-27 = 24 linhas de dado bruto na mesma ordem/convenção de hora.
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from services.mpfm_calibration import (
    SEP_AGUA_COLUMNS,
    SEP_GAS_COLUMNS,
    SEP_METER_TAGS,
    SEP_OLEO_COLUMNS,
    KNOWN_METERS,
    find_meter,
    _fetch_mpfm_hours,
    _fetch_sep_hours,
)

TEMPLATE_FILE = Path(__file__).resolve().parent.parent / "data" / "templates" / "MPFM_Desempenho_Modelo.xlsm"

DESEMPENHO_ROOT = (
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "3. Registros de Operação SGM Multifasico" / "3.4 Avaliação Desempenho"
)

# Coluna (aba "MPFM") -> metric_name em measurements_curated (row_kind='hourly').
MPFM_SHEET_COLUMNS: dict[str, str] = {
    "F": "MPFM uncorr Óleo (t)", "G": "MPFM uncorr Gás (t)", "H": "MPFM uncorr Água (t)",
    "I": "MPFM uncorr HC (t)", "J": "MPFM uncorr Total (t)",
    "K": "MPFM corr Óleo (t)", "L": "MPFM corr Gás (t)", "M": "MPFM corr Água (t)",
    "N": "MPFM corr HC (t)", "O": "MPFM corr Total (t)",
    "P": "PVT mass Óleo (t)", "Q": "PVT mass Gás (t)", "R": "PVT mass Água (t)",
    "S": "PVT vol Óleo (m³)", "T": "PVT vol Gás (Sm³)", "U": "PVT vol Água (m³)",
    "V": "PVT @20 mass Óleo (t)", "W": "PVT @20 mass Gás (t)", "X": "PVT @20 mass Água (t)",
    "Y": "PVT @20 vol Óleo (m³)", "Z": "PVT @20 vol Gás (Sm³)", "AA": "PVT @20 vol Água (m³)",
    "AB": "Pressão (barg)", "AC": "Temperatura (°C)",
    "AD": "Dens. Óleo (kg/m³)", "AE": "Dens. Gás (kg/m³)", "AF": "Dens. Água (kg/m³)",
}

_MONTH_ABBR_PT = {
    1: "JAN", 2: "FEV", 3: "MAR", 4: "ABR", 5: "MAI", 6: "JUN",
    7: "JUL", 8: "AGO", 9: "SET", 10: "OUT", 11: "NOV", 12: "DEZ",
}


def _display_hour(hour_dt: datetime) -> int:
    """Convenção confirmada no arquivo real: hour_ref=0 é mostrado como 24,
    mantendo a mesma data real (sem deslocar para o dia seguinte)."""
    return 24 if hour_dt.hour == 0 else hour_dt.hour


def _sep_lookup_key(hour_dt: datetime) -> tuple[str, int]:
    """As tabelas sep_*_detail usam hour_ref 1-24 por dia (nunca 0): a meia-
    noite (hour_dt.hour==0) é armazenada como hour_ref=24 do dia ANTERIOR,
    não como hour_ref=0 do dia atual. Confirmado por inspeção direta do
    banco (measurements_active): MIN(hour_ref)=1, MAX=24, para os 3
    row_kind de separador."""
    if hour_dt.hour == 0:
        prev_day = (hour_dt - timedelta(days=1)).strftime("%Y-%m-%d")
        return prev_day, 24
    return hour_dt.strftime("%Y-%m-%d"), hour_dt.hour


def build_desempenho_workbook(db_conn, bank: str, tag: str, start_dt: datetime) -> dict[str, Any]:
    """Gera uma cópia do modelo de Avaliação de Desempenho preenchida com os
    dados horários de MPFM e separador para a janela de 24h iniciando em
    `start_dt` (qualquer hora cheia). Não sobrescreve o modelo; sempre salva
    em um arquivo novo."""
    meter = find_meter(bank, tag)
    if meter is None:
        raise ValueError(f"Medidor não reconhecido: bank={bank} tag={tag}. Use um dos medidores cadastrados.")
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Modelo de Avaliação de Desempenho não encontrado: {TEMPLATE_FILE}")

    original_start = start_dt
    start_dt = start_dt.replace(minute=0, second=0, microsecond=0)

    hours = [start_dt + timedelta(hours=i) for i in range(24)]
    end_dt = hours[-1] + timedelta(hours=1)
    day_refs = sorted({h.strftime("%Y-%m-%d") for h in hours})

    mpfm_data = _fetch_mpfm_hours(db_conn, bank, tag, hours)
    missing_mpfm_hours = [h.strftime("%Y-%m-%d %H:%M") for h in hours if h not in mpfm_data]

    # Busca também o dia ANTERIOR ao 1º dia da janela: se a janela cair
    # exatamente na meia-noite, essa hora é lida como hour_ref=24 do dia
    # anterior (ver _sep_lookup_key), não hour_ref=0 do dia atual.
    first_day_dt = datetime.strptime(day_refs[0], "%Y-%m-%d")
    extended_day_refs = [(first_day_dt - timedelta(days=1)).strftime("%Y-%m-%d")] + list(day_refs)
    sep_oleo = _fetch_sep_hours(db_conn, "sep_oleo_detail", extended_day_refs)
    sep_gas = _fetch_sep_hours(db_conn, "sep_gas_detail", extended_day_refs)
    sep_agua = _fetch_sep_hours(db_conn, "sep_agua_detail", extended_day_refs)

    warnings: list[str] = []
    if original_start != start_dt:
        warnings.append(
            f"O início informado ({original_start.strftime('%Y-%m-%d %H:%M:%S')}) foi ajustado para hora cheia "
            f"({start_dt.strftime('%Y-%m-%d %H:%M')}) — a planilha trabalha com dados horários, não por minuto."
        )

    tag_folder = meter["tag"].replace("_", "-")
    month_folder = f"Verificacao_{_MONTH_ABBR_PT.get(start_dt.month, start_dt.strftime('%b').upper())}{start_dt.strftime('%y')}"
    out_dir = DESEMPENHO_ROOT / tag_folder / month_folder
    out_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"MPFM_Desempenho_{tag_folder}_{start_dt.strftime('%Y%m%d_%H%M')}"
    out_file = out_dir / f"{base_name}.xlsm"
    attempt = 1
    while out_file.exists():
        attempt += 1
        out_file = out_dir / f"{base_name}_v{attempt}.xlsm"

    import shutil

    shutil.copy2(TEMPLATE_FILE, out_file)

    from openpyxl import load_workbook

    wb = load_workbook(out_file, keep_vba=True)
    try:
        ws_main = wb["1-Registro_Principal"]
        ws_main["D24"] = start_dt
        ws_main["D25"] = end_dt

        ws_mpfm = wb["MPFM"]
        tipo = "Topside" if meter["tag"].startswith("Riser_") else "Subsea"
        for i, hour_dt in enumerate(hours):
            row = 2 + i
            values = mpfm_data.get(hour_dt, {})
            ws_mpfm[f"A{row}"] = hour_dt.date()
            ws_mpfm[f"B{row}"] = _display_hour(hour_dt)
            ws_mpfm[f"C{row}"] = bank
            ws_mpfm[f"D{row}"] = tipo
            ws_mpfm[f"E{row}"] = tag
            for col, metric_name in MPFM_SHEET_COLUMNS.items():
                ws_mpfm[f"{col}{row}"] = values.get(metric_name)

        missing_sep = {"oleo": 0, "gas": 0, "agua": 0}
        sep_sheets = {
            "oleo": (wb["separador oleo"], SEP_METER_TAGS["oleo"], sep_oleo, SEP_OLEO_COLUMNS),
            "gas": (wb["separador gas"], SEP_METER_TAGS["gas"], sep_gas, SEP_GAS_COLUMNS),
            "agua": (wb["separador agua"], SEP_METER_TAGS["agua"], sep_agua, SEP_AGUA_COLUMNS),
        }
        for fluid, (ws, sep_tag, sep_data, column_map) in sep_sheets.items():
            ws["A1"] = f"Data: {day_refs[0]}  |  TAG: {sep_tag}  |  Meter ID: {sep_tag}"
            for i, hour_dt in enumerate(hours):
                row = 4 + i
                lookup_day, lookup_hour = _sep_lookup_key(hour_dt)
                values = sep_data.get(lookup_day, {}).get(lookup_hour, {})
                ws[f"A{row}"] = _display_hour(hour_dt)
                if not values:
                    missing_sep[fluid] += 1
                for col, metric_name in column_map.items():
                    # colunas do mapa (SEP_*_COLUMNS) são relativas à aba de
                    # calibração (onde "Hora" fica na coluna C, 1ª métrica em D);
                    # aqui "Hora" fica na coluna A e a 1ª métrica em B, então
                    # deslocamos 2 posições para a esquerda (D->B, E->C, ...).
                    shifted_col = _shift_column(col, -2)
                    ws[f"{shifted_col}{row}"] = values.get(metric_name)

        wb.save(out_file)
    finally:
        wb.close()

    if missing_mpfm_hours:
        warnings.append(f"{len(missing_mpfm_hours)} hora(s) sem dado MPFM oficial no banco: {', '.join(missing_mpfm_hours[:6])}{'...' if len(missing_mpfm_hours) > 6 else ''}")
    for fluid, count in missing_sep.items():
        if count:
            warnings.append(f"{count} hora(s) sem dado do separador ({fluid}) na janela {start_dt.strftime('%Y-%m-%d %H:%M')} -> {end_dt.strftime('%Y-%m-%d %H:%M')}.")

    return {
        "ok": True,
        "file_path": str(out_file),
        "file_name": out_file.name,
        "meter": meter,
        "window_start": start_dt.isoformat(timespec="minutes"),
        "window_end": end_dt.isoformat(timespec="minutes"),
        "days": day_refs,
        "mpfm_hours_found": 24 - len(missing_mpfm_hours),
        "sep_hours_missing": missing_sep,
        "warnings": warnings,
    }


def _shift_column(col_letter: str, offset: int) -> str:
    """Desloca uma letra de coluna Excel (ex.: 'D' com offset -3 -> 'A')."""
    from openpyxl.utils import column_index_from_string, get_column_letter

    idx = column_index_from_string(col_letter) + offset
    if idx < 1:
        raise ValueError(f"Coluna resultante inválida para {col_letter} com offset {offset}")
    return get_column_letter(idx)
