"""
Unit tests for portfolio_visualizer.read_report function.

Tests cover:
- Successfully reading a valid Excel file
- Handling file not found (sys.exit(1))
- Handling invalid/corrupt Excel file (sys.exit(1))
"""

import pytest
import pandas as pd
from pathlib import Path
from unittest.mock import patch
import tempfile
import os

from backend.utils.portfolio_visualizer import read_report


@pytest.fixture
def valid_excel_file(tmp_path):
    """Create a minimal valid Excel file for testing."""
    df = pd.DataFrame({
        "End Date": ["2024-01-01", "2024-02-01"],
        "Closing Balance": [100000.0, 105000.0],
        "Principal Change": [100000.0, 0.0],
    })
    file_path = tmp_path / "test_report.xlsx"
    df.to_excel(file_path, index=False, engine="openpyxl")
    return str(file_path)


@pytest.fixture
def invalid_excel_file(tmp_path):
    """Create a file that is not a valid Excel workbook."""
    file_path = tmp_path / "invalid.xlsx"
    file_path.write_text("this is not an excel file")
    return str(file_path)


class TestReadReport:
    """Tests for read_report function."""

    def test_reads_valid_excel_file(self, valid_excel_file):
        """read_report should return a DataFrame from a valid Excel file."""
        result = read_report(valid_excel_file)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert "End Date" in result.columns
        assert "Closing Balance" in result.columns
        assert "Principal Change" in result.columns

    def test_exits_on_file_not_found(self):
        """read_report should call sys.exit(1) when the file does not exist."""
        with pytest.raises(SystemExit) as exc_info:
            read_report("/nonexistent/path/to/report.xlsx")
        assert exc_info.value.code == 1

    def test_exits_on_invalid_excel(self, invalid_excel_file):
        """read_report should call sys.exit(1) for an invalid Excel file."""
        with pytest.raises(SystemExit) as exc_info:
            read_report(invalid_excel_file)
        assert exc_info.value.code == 1

    def test_logs_error_with_file_path_on_not_found(self, caplog):
        """read_report should log the file path when the file is not found."""
        missing_path = "/some/missing/file.xlsx"
        with pytest.raises(SystemExit):
            read_report(missing_path)
        assert missing_path in caplog.text

    def test_logs_error_with_file_path_on_invalid_excel(self, invalid_excel_file, caplog):
        """read_report should log the file path when the file is invalid."""
        with pytest.raises(SystemExit):
            read_report(invalid_excel_file)
        assert invalid_excel_file in caplog.text

    def test_reads_first_sheet_only(self, tmp_path):
        """read_report should read from the first sheet of the workbook."""
        file_path = tmp_path / "multi_sheet.xlsx"
        with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
            pd.DataFrame({"A": [1, 2, 3]}).to_excel(writer, sheet_name="First", index=False)
            pd.DataFrame({"B": [4, 5, 6]}).to_excel(writer, sheet_name="Second", index=False)

        result = read_report(str(file_path))
        assert "A" in result.columns
        assert "B" not in result.columns
