"""Verify and update IRPEF tax brackets across all Calcolo Irpef sheets.

The Beta template has 15 Calcolo Irpef sheets. Each contains two bracket
tables (B5:D10 for lavoro dipendente, J5:L10 for redditi assimilati) with
6 rows of progressive IRPEF rates.

Each sheet's F3 cell pulls the reddito imponibile from a specific PF3 row
via formula -- we do NOT touch F3.

We only verify/update the bracket values to match 2025 structural rates.
"""

from config import FISCAL_CONSTANTS

# All 15 Calcolo Irpef sheet names in the Beta template
IRPEF_SHEET_NAMES = [
    "Calcolo Irpef Scen 1",
    "Calcolo Irpef Scen 2_1",
    "Calcolo Irpef Scen 2_2",
    "Calcolo Irpef Scen 2_3",
    "Calcolo Irpef Scen 2_4",
    "Calcolo Irpef Scen 2_5",
    "Calcolo Irpef Scen 4_1",
    "Calcolo Irpef Scen 4_2",
    "Calcolo Irpef Scen 4_3",
    "Calcolo Irpef Scen 4_4",
    "Calcolo Irpef Scen 4_5",
    "Calcolo Irpef (5)",
    "Calcolo Irpef (6)",
    "Calcolo Irpef (7)",
    "Calcolo Irpef (8)",
    "Calcolo Irpef (9)",
]

# 2025 structural IRPEF brackets: (from, to, rate)
# 6 rows in the template covering the progressive scale
_IRPEF_2025_BRACKETS = [
    # row 5:  0 - 15,000 at 23%
    (0, 15_000, 0.23),
    # row 6:  15,000 - 28,000 at 23%
    (15_000, 28_000, 0.23),
    # row 7:  28,000 - 50,000 at 35%
    (28_000, 50_000, 0.35),
    # row 8:  50,000 - 75,000 at 43%
    (50_000, 75_000, 0.43),
    # row 9:  75,000 - 100,000 at 43%
    (75_000, 100_000, 0.43),
    # row 10: 100,000+ at 43%
    (100_000, 100_000_000, 0.43),
]


def compila_calcolo_irpef(wb, fiscal_constants: dict | None = None) -> None:
    """Verify and update IRPEF tax brackets across all Calcolo Irpef sheets.

    For each of the 15 (or 16) sheets:
    - Check bracket values in B5:D10 (lavoro dipendente side)
    - Check bracket values in J5:L10 (redditi assimilati side)
    - Update any that don't match 2025 structural rates

    Args:
        wb: openpyxl Workbook (already loaded, not data_only)
        fiscal_constants: Optional override; defaults to config.FISCAL_CONSTANTS
    """
    if fiscal_constants is None:
        fiscal_constants = FISCAL_CONSTANTS

    for sheet_name in IRPEF_SHEET_NAMES:
        if sheet_name not in wb.sheetnames:
            continue
        sheet = wb[sheet_name]
        _update_bracket_table(sheet, col_from=2, col_to=3, col_rate=4)  # B, C, D
        _update_bracket_table(sheet, col_from=10, col_to=11, col_rate=12)  # J, K, L


def _update_bracket_table(sheet, col_from: int, col_to: int, col_rate: int) -> None:
    """Update a single bracket table (6 rows starting at row 5).

    Only writes if the current value differs from the expected 2025 value.
    """
    for i, (val_from, val_to, rate) in enumerate(_IRPEF_2025_BRACKETS):
        row = 5 + i

        current_from = sheet.cell(row=row, column=col_from).value
        current_to = sheet.cell(row=row, column=col_to).value
        current_rate = sheet.cell(row=row, column=col_rate).value

        if current_from != val_from:
            sheet.cell(row=row, column=col_from).value = val_from
        if current_to != val_to:
            sheet.cell(row=row, column=col_to).value = val_to
        if current_rate != rate:
            sheet.cell(row=row, column=col_rate).value = rate
