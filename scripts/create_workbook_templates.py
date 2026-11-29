"""Create the distributable workbook templates when packaging the application."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo

from services.importing.monthly_workbook_service import BASE_UNICA_COLUMNS


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"


def build_monthly_template(path: Path) -> None:
    workbook = Workbook()
    workbook.remove(workbook.active)
    layout = {
        "BASE_UNICA_MES": (2, BASE_UNICA_COLUMNS),
        "DAILYS": (3, BASE_UNICA_COLUMNS),
        "HOURLYS": (3, BASE_UNICA_COLUMNS),
        "RECON": (3, BASE_UNICA_COLUMNS),
        "ALERTAS_MES": (3, ["day_ref", "severity", "issue_type", "ref_key", "details", "created_at"]),
        "STATUS_MES": (1, ["Status"]),
    }
    for name, (start_col, columns) in layout.items():
        sheet = workbook.create_sheet(name)
        sheet.freeze_panes = sheet.cell(2, start_col)
        sheet.sheet_view.showGridLines = False
        for offset, header in enumerate(columns):
            cell = sheet.cell(1, start_col + offset, header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17365D")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            sheet.cell(2, start_col + offset).fill = PatternFill("solid", fgColor="EAF2F8")
            sheet.cell(2, start_col + offset).alignment = Alignment(horizontal="center", vertical="center")
            sheet.cell(3, start_col + offset).alignment = Alignment(horizontal="center", vertical="center")
        if name == "BASE_UNICA_MES":
            end_col = sheet.cell(1, start_col + len(columns) - 1).column_letter
            table = Table(displayName="tblBaseUnicaMes", ref=f"B1:{end_col}2")
            table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium9", showRowStripes=True)
            sheet.add_table(table)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)


if __name__ == "__main__":
    build_monthly_template(TEMPLATES / "MPFM_MAR_template.xlsx")
    print(TEMPLATES / "MPFM_MAR_template.xlsx")
