"""Tests for backend.utils.export_utils module."""

import csv
import io

import pytest
from openpyxl import load_workbook

from backend.utils.export_utils import to_csv, to_xlsx


# ── Test data ─────────────────────────────────────────────────────────────────

SAMPLE_ROWS = [
    {"loan_id": 1, "borrower_name": "Alice", "principal": 10000.00, "status": "Active"},
    {"loan_id": 2, "borrower_name": "Bob", "principal": 25000.00, "status": "Pending"},
]

COLUMNS = ["loan_id", "borrower_name", "principal", "status"]


# ── CSV tests ─────────────────────────────────────────────────────────────────


class TestToCSV:
    def test_returns_bytes(self):
        result = to_csv(SAMPLE_ROWS, COLUMNS)
        assert isinstance(result, bytes)

    def test_utf8_encoded(self):
        result = to_csv(SAMPLE_ROWS, COLUMNS)
        text = result.decode("utf-8")
        assert "Alice" in text

    def test_header_row(self):
        result = to_csv(SAMPLE_ROWS, COLUMNS)
        reader = csv.reader(io.StringIO(result.decode("utf-8")))
        header = next(reader)
        assert header == COLUMNS

    def test_data_rows(self):
        result = to_csv(SAMPLE_ROWS, COLUMNS)
        reader = csv.reader(io.StringIO(result.decode("utf-8")))
        next(reader)  # skip header
        rows = list(reader)
        assert len(rows) == 2
        assert rows[0] == ["1", "Alice", "10000.0", "Active"]
        assert rows[1] == ["2", "Bob", "25000.0", "Pending"]

    def test_missing_keys_use_empty_string(self):
        rows = [{"loan_id": 3, "borrower_name": "Charlie"}]
        result = to_csv(rows, COLUMNS)
        reader = csv.reader(io.StringIO(result.decode("utf-8")))
        next(reader)  # skip header
        data_row = next(reader)
        assert data_row == ["3", "Charlie", "", ""]

    def test_empty_rows(self):
        result = to_csv([], COLUMNS)
        reader = csv.reader(io.StringIO(result.decode("utf-8")))
        header = next(reader)
        assert header == COLUMNS
        remaining = list(reader)
        assert remaining == []

    def test_empty_columns(self):
        result = to_csv(SAMPLE_ROWS, [])
        reader = csv.reader(io.StringIO(result.decode("utf-8")))
        header = next(reader)
        assert header == []


# ── XLSX tests ────────────────────────────────────────────────────────────────


class TestToXLSX:
    def _load_ws(self, rows, columns):
        xlsx_bytes = to_xlsx(rows, columns)
        wb = load_workbook(io.BytesIO(xlsx_bytes))
        return wb.active

    def test_returns_bytes(self):
        result = to_xlsx(SAMPLE_ROWS, COLUMNS)
        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_worksheet_title(self):
        ws = self._load_ws(SAMPLE_ROWS, COLUMNS)
        assert ws.title == "Loans Export"

    def test_header_row_values(self):
        ws = self._load_ws(SAMPLE_ROWS, COLUMNS)
        header = [ws.cell(1, i).value for i in range(1, len(COLUMNS) + 1)]
        assert header == COLUMNS

    def test_header_row_bold(self):
        ws = self._load_ws(SAMPLE_ROWS, COLUMNS)
        for col_idx in range(1, len(COLUMNS) + 1):
            assert ws.cell(1, col_idx).font.bold is True

    def test_data_row_values(self):
        ws = self._load_ws(SAMPLE_ROWS, COLUMNS)
        assert ws.cell(2, 1).value == 1
        assert ws.cell(2, 2).value == "Alice"
        assert ws.cell(2, 3).value == 10000.0
        assert ws.cell(2, 4).value == "Active"
        assert ws.cell(3, 1).value == 2
        assert ws.cell(3, 2).value == "Bob"

    def test_missing_keys_use_empty_string(self):
        rows = [{"loan_id": 5}]
        ws = self._load_ws(rows, COLUMNS)
        assert ws.cell(2, 1).value == 5
        # openpyxl reads empty string cells back as None
        assert ws.cell(2, 2).value in ("", None)
        assert ws.cell(2, 3).value in ("", None)

    def test_column_widths_minimum_12(self):
        ws = self._load_ws(SAMPLE_ROWS, COLUMNS)
        for col_idx, col_name in enumerate(COLUMNS, start=1):
            col_letter = ws.cell(row=1, column=col_idx).column_letter
            width = ws.column_dimensions[col_letter].width
            assert width >= 12

    def test_column_widths_based_on_header_length(self):
        ws = self._load_ws(SAMPLE_ROWS, COLUMNS)
        for col_idx, col_name in enumerate(COLUMNS, start=1):
            col_letter = ws.cell(row=1, column=col_idx).column_letter
            expected = max(len(str(col_name)) + 4, 12)
            assert ws.column_dimensions[col_letter].width == expected

    def test_empty_rows(self):
        ws = self._load_ws([], COLUMNS)
        assert ws.cell(1, 1).value == "loan_id"
        assert ws.cell(2, 1).value is None
