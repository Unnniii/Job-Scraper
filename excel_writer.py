"""
Excel Writer — appends new jobs to Jobs_Found.xlsx
Creates the file with a formatted header if it doesn't exist.
"""

from pathlib import Path
from datetime import datetime
import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, GradientFill
)
from openpyxl.utils import get_column_letter

EXCEL_PATH = Path("Jobs_Found.xlsx")

COLUMNS = [
    ("Date Found",    15),
    ("Company",       22),
    ("Job Title",     35),
    ("Location",      20),
    ("Salary",        18),
    ("Posted Date",   15),
    ("Status",        14),
    ("Apply Link",    50),
]

# Header style
HEADER_FILL  = PatternFill("solid", fgColor="1D3557")   # dark navy
HEADER_FONT  = Font(name="Arial", bold=True, color="FFFFFF", size=10)
HEADER_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)

# New row fill (alternating)
ROW_FILL_A = PatternFill("solid", fgColor="EBF5FB")   # light blue
ROW_FILL_B = PatternFill("solid", fgColor="FFFFFF")

# Status cell colour map
STATUS_FILLS = {
    "New":        PatternFill("solid", fgColor="D5F5E3"),   # green
    "Applied":    PatternFill("solid", fgColor="D6EAF8"),   # blue
    "Reviewing":  PatternFill("solid", fgColor="FEF9E7"),   # yellow
    "Rejected":   PatternFill("solid", fgColor="FDEDEC"),   # red
}

THIN_BORDER = Border(
    left=Side(style="thin", color="C8D6E5"),
    right=Side(style="thin", color="C8D6E5"),
    top=Side(style="thin", color="C8D6E5"),
    bottom=Side(style="thin", color="C8D6E5"),
)


def _create_workbook() -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Jobs Found"

    # ── Freeze pane below header ──
    ws.freeze_panes = "A2"

    # ── Header row ───────────────
    ws.row_dimensions[1].height = 28
    for col_idx, (col_name, col_width) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font   = HEADER_FONT
        cell.fill   = HEADER_FILL
        cell.alignment = HEADER_ALIGN
        cell.border = THIN_BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = col_width

    # ── Dashboard tab ─────────────
    dash = wb.create_sheet("Dashboard")
    dash["A1"] = "Job Bot Dashboard"
    dash["A1"].font = Font(name="Arial", bold=True, size=14)
    dash["A3"] = "Total jobs found:"
    dash["B3"] = "=COUNTA('Jobs Found'!A:A)-1"
    dash["A4"] = "New (not applied):"
    dash["B4"] = "=COUNTIF('Jobs Found'!G:G,\"New\")"
    dash["A5"] = "Applied:"
    dash["B5"] = "=COUNTIF('Jobs Found'!G:G,\"Applied\")"
    dash["A6"] = "Last updated:"
    dash["B6"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    for cell in [dash["A3"], dash["A4"], dash["A5"], dash["A6"]]:
        cell.font = Font(name="Arial", bold=True, size=10)
    for cell in [dash["B3"], dash["B4"], dash["B5"], dash["B6"]]:
        cell.font = Font(name="Arial", size=10)
    dash.column_dimensions["A"].width = 22
    dash.column_dimensions["B"].width = 18

    wb.active = wb["Jobs Found"]
    return wb


def _get_or_create_workbook() -> tuple[openpyxl.Workbook, object]:
    if EXCEL_PATH.exists():
        wb = openpyxl.load_workbook(EXCEL_PATH)
        ws = wb["Jobs Found"]
    else:
        wb = _create_workbook()
        ws = wb["Jobs Found"]
    return wb, ws


def append_to_excel(jobs: list[dict]):
    wb, ws = _get_or_create_workbook()

    today = datetime.now().strftime("%Y-%m-%d")
    next_row = ws.max_row + 1

    for job in jobs:
        row_fill = ROW_FILL_A if next_row % 2 == 0 else ROW_FILL_B
        values = [
            today,
            job.get("company", ""),
            job.get("title", ""),
            job.get("location", "UK"),
            job.get("salary", ""),
            job.get("posted_date", ""),
            "New",
            job.get("url", ""),
        ]

        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=next_row, column=col_idx, value=value)
            cell.font      = Font(name="Arial", size=9)
            cell.fill      = row_fill
            cell.border    = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=False)

            # Hyperlink for Apply Link column
            if col_idx == 8 and value and value.startswith("http"):
                cell.hyperlink = value
                cell.font  = Font(name="Arial", size=9, color="0563C1", underline="single")
                cell.value = "Apply →"

            # Status colour
            if col_idx == 7:
                cell.fill = STATUS_FILLS.get("New", row_fill)
                cell.alignment = Alignment(horizontal="center", vertical="center")

        ws.row_dimensions[next_row].height = 18
        next_row += 1

    # Update dashboard last-updated timestamp
    try:
        dash = wb["Dashboard"]
        dash["B6"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    except Exception:
        pass

    wb.save(EXCEL_PATH)
    print(f"[Excel] {len(jobs)} new jobs written to {EXCEL_PATH}")
