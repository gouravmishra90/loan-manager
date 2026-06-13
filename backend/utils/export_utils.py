"""
Export utilities for CSV and Excel file generation.

Both functions accept a list of row dicts and a list of column keys,
and return bytes suitable for HTTP response streaming.
"""

import csv
import io
from typing import List

from openpyxl import Workbook
from openpyxl.styles import Font


def to_csv(rows: List[dict], columns: List[str]) -> bytes:
    """
    Serialize rows to CSV format.

    Args:
        rows:    List of dicts, each representing one data row.
        columns: Ordered list of column keys to include.

    Returns:
        UTF-8 encoded bytes of the CSV file content.
    """
    output = io.StringIO()
    writer = csv.writer(output)

    # Header row
    writer.writerow(columns)

    # Data rows
    for row in rows:
        writer.writerow([row.get(col, "") for col in columns])

    return output.getvalue().encode("utf-8")


def to_xlsx(rows: List[dict], columns: List[str]) -> bytes:
    """
    Serialize rows to Excel (.xlsx) format.

    Args:
        rows:    List of dicts, each representing one data row.
        columns: Ordered list of column keys to include.

    Returns:
        Bytes of the .xlsx file content.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Loans Export"

    # Header row (bold)
    bold_font = Font(bold=True)
    for col_idx, col_name in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font = bold_font

    # Data rows
    for row_idx, row in enumerate(rows, start=2):
        for col_idx, col_name in enumerate(columns, start=1):
            value = row.get(col_name, "")
            ws.cell(row=row_idx, column=col_idx, value=value)

    # Auto-size columns (min width 12)
    for col_idx, col_name in enumerate(columns, start=1):
        col_letter = ws.cell(row=1, column=col_idx).column_letter
        ws.column_dimensions[col_letter].width = max(len(str(col_name)) + 4, 12)

    # Save to bytes
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()
