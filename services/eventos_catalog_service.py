from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

# Nome padrão dos arquivos "Operator Change Log" encontrados em 3.1.8_EVENTOS_FCS320:
#   "MM.DD.YYYY - <Nome do poço/sistema> - <TAG/Instrumento>.pdf"
# Relatórios de configuração pontual (ex.: "... Configuration.pdf") são ignorados,
# pois não representam um poço/TAG com histórico de troca de parâmetro.
_CHANGE_LOG_RE = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4}) - (.+) - (.+)\.pdf$", re.IGNORECASE)

DEFAULT_EVENTOS_BASE_DIR = str(
    Path.home() / "OneDrive - Equinor" / "DPB FPSO Bacalhau - Metering - 02 MULTIPHASE MANAGEMENT SYSTEM"
    / "3.1 Registros Diarios MPFM" / "3.1.8_EVENTOS_FCS320"
)

_MONTH_FOLDERS = {
    "01": "01. Janeiro", "02": "02. Fevereiro", "03": "03. Março", "04": "04. Abril",
    "05": "05. Maio", "06": "06. Junho", "07": "07. Julho", "08": "08. Agosto",
    "09": "09. Setembro", "10": "10. Outubro", "11": "11. Novembro", "12": "12. Dezembro",
}


def scan_change_log_catalog(base_dir: str | Path, repo, year: str = "") -> dict:
    """Varre 3.1.8_EVENTOS_FCS320/<ano>/<mês>/ por arquivos 'Operator Change Log'
    e registra apenas: poço/sistema, TAG/instrumento, mês, data do relatório e arquivo.
    Não abre/parseia o conteúdo interno do PDF (histórico de valores trocados).
    """
    base = Path(base_dir)
    found = 0
    upserted = 0
    errors: list[str] = []
    months_scanned: list[str] = []

    if not base.exists():
        return {"ok": False, "error": f"Pasta não encontrada: {base}", "found": 0, "upserted": 0}

    year_dirs = [d for d in base.iterdir() if d.is_dir() and (not year or d.name == year)]
    for year_dir in sorted(year_dirs):
        for month_num, month_name in _MONTH_FOLDERS.items():
            month_dir = year_dir / month_name
            if not month_dir.exists():
                continue
            month_ref = f"{year_dir.name}-{month_num}"
            months_scanned.append(month_ref)
            for entry in sorted(month_dir.iterdir()):
                if not entry.is_file():
                    continue
                match = _CHANGE_LOG_RE.match(entry.name)
                if not match:
                    continue
                mm, dd, yyyy, well_name, tag = match.groups()
                if well_name.strip().lower().endswith("configuration") or "configuration" in tag.strip().lower():
                    continue
                found += 1
                try:
                    report_date = f"{yyyy}-{mm}-{dd}"
                    repo.upsert_entry(
                        {
                            "well_operator_name": well_name.strip(),
                            "tag_instrument": tag.strip(),
                            "month_ref": month_ref,
                            "report_date": report_date,
                            "filename": entry.name,
                            "file_path": str(entry),
                            "source_folder": str(month_dir),
                        }
                    )
                    upserted += 1
                except Exception as exc:
                    errors.append(f"{entry.name}: {exc}")

    return {
        "ok": True,
        "base_dir": str(base),
        "months_scanned": months_scanned,
        "found": found,
        "upserted": upserted,
        "errors": errors,
        "scanned_at": datetime.now().isoformat(timespec="seconds"),
    }
