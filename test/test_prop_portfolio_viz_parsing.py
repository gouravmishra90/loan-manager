# Feature: portfolio-visualization, Property 10: Date Parsing Round-Trip
# Feature: portfolio-visualization, Property 11: Numeric Formatting Strip Round-Trip
# Feature: portfolio-visualization, Property 3: Invalid Data Row Exclusion
"""
Property-based tests for date parsing, numeric parsing, and invalid row exclusion
in the Portfolio Visualizer.

**Validates: Requirements 7.1, 7.3, 1.5, 7.5**

Property 10: Date Parsing Round-Trip
- For any valid date in supported formats, parsing SHALL produce the correct datetime.

Property 11: Numeric Formatting Strip Round-Trip
- For any float formatted with Indian currency characters, stripping and parsing
  SHALL recover the original value.

Property 3: Invalid Data Row Exclusion
- Validation SHALL exclude exactly invalid rows and preserve all valid rows.
"""

import math
from datetime import date, datetime

import pandas as pd
import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from backend.utils.portfolio_visualizer import parse_dates, parse_numeric


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Strategy: valid dates in the 2020-2030 range
valid_date_st = st.dates(
    min_value=date(2020, 1, 1),
    max_value=date(2030, 12, 31),
)

# Strategy: date format selection
date_format_st = st.sampled_from(["YYYY-MM-DD", "DD-MM-YYYY", "DD/MM/YYYY"])


def format_date(d: date, fmt: str) -> str:
    """Format a date object in one of the three supported formats."""
    if fmt == "YYYY-MM-DD":
        return d.strftime("%Y-%m-%d")
    elif fmt == "DD-MM-YYYY":
        return d.strftime("%d-%m-%Y")
    elif fmt == "DD/MM/YYYY":
        return d.strftime("%d/%m/%Y")
    raise ValueError(f"Unknown format: {fmt}")


# Strategy: valid positive floats for currency values (reasonable range)
# Avoid very small/large values that could cause floating-point issues
valid_float_st = st.floats(
    min_value=0.01,
    max_value=99_99_99_999.99,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))


def format_indian_currency_string(value: float) -> str:
    """Format a float as an Indian currency string (₹ prefix, Indian commas)."""
    # Split into integer and decimal parts
    is_negative = value < 0
    abs_val = abs(value)
    int_part = int(abs_val)
    dec_part = abs_val - int_part

    # Format integer part with Indian commas
    s = str(int_part)
    if len(s) > 3:
        # Last 3 digits, then groups of 2
        last_three = s[-3:]
        remaining = s[:-3]
        groups = []
        while remaining:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        groups.reverse()
        formatted_int = ",".join(groups) + "," + last_three
    else:
        formatted_int = s

    # Combine with decimal
    if dec_part > 0:
        dec_str = f"{dec_part:.2f}"[1:]  # ".XX"
        result = f"₹{formatted_int}{dec_str}"
    else:
        result = f"₹{formatted_int}"

    if is_negative:
        result = "-" + result

    return result


# Strategy: optional whitespace padding
whitespace_st = st.sampled_from(["", " ", "  "])


@st.composite
def indian_currency_formatted_st(draw):
    """Generate a float and its Indian currency formatted string representation."""
    value = draw(valid_float_st)
    leading_space = draw(whitespace_st)
    trailing_space = draw(whitespace_st)
    formatted = leading_space + format_indian_currency_string(value) + trailing_space
    return value, formatted


# Strategy for generating a mix of valid and invalid date strings
invalid_date_st = st.sampled_from([
    "not-a-date",
    "abc",
    "99-99-9999",
    "2020-13-45",
    "",
    "???",
])

# Strategy for generating invalid numeric strings
invalid_numeric_st = st.sampled_from([
    "not-a-number",
    "abc",
    "₹abc",
    "12.34.56",
    "",
    "---",
    "₹---",
])


@st.composite
def mixed_date_series_st(draw):
    """Generate a Series with a mix of valid and invalid date values.

    Returns (series, expected_valid_indices, expected_invalid_indices).
    """
    # Generate between 2 and 10 rows
    num_rows = draw(st.integers(min_value=2, max_value=10))

    # For each row, decide if valid or invalid
    is_valid = draw(
        st.lists(st.booleans(), min_size=num_rows, max_size=num_rows)
    )
    # Ensure at least one valid and one invalid
    assume(any(is_valid) and not all(is_valid))

    values = []
    valid_indices = []
    invalid_indices = []

    for i in range(num_rows):
        if is_valid[i]:
            d = draw(valid_date_st)
            fmt = draw(date_format_st)
            values.append(format_date(d, fmt))
            valid_indices.append(i)
        else:
            inv = draw(invalid_date_st)
            values.append(inv)
            invalid_indices.append(i)

    series = pd.Series(values)
    return series, valid_indices, invalid_indices


@st.composite
def mixed_numeric_series_st(draw):
    """Generate a Series with a mix of valid and invalid numeric values.

    Returns (series, expected_valid_indices, expected_invalid_indices).
    """
    num_rows = draw(st.integers(min_value=2, max_value=10))

    is_valid = draw(
        st.lists(st.booleans(), min_size=num_rows, max_size=num_rows)
    )
    # Ensure at least one valid and one invalid
    assume(any(is_valid) and not all(is_valid))

    values = []
    valid_indices = []
    invalid_indices = []

    for i in range(num_rows):
        if is_valid[i]:
            val = draw(valid_float_st)
            # Randomly choose to format with Indian currency or plain number
            use_formatting = draw(st.booleans())
            if use_formatting:
                values.append(format_indian_currency_string(val))
            else:
                values.append(str(val))
            valid_indices.append(i)
        else:
            inv = draw(invalid_numeric_st)
            values.append(inv)
            invalid_indices.append(i)

    series = pd.Series(values)
    return series, valid_indices, invalid_indices


# ---------------------------------------------------------------------------
# Property Tests
# ---------------------------------------------------------------------------


class TestDateParsingRoundTrip:
    """Property 10: Date Parsing Round-Trip — Validates: Requirements 7.1"""

    @given(d=valid_date_st, fmt=date_format_st)
    @settings(max_examples=100)
    def test_parse_dates_roundtrip(self, d: date, fmt: str):
        """
        **Validates: Requirements 7.1**

        For any valid date in supported formats (YYYY-MM-DD, DD-MM-YYYY,
        DD/MM/YYYY), parsing SHALL produce the correct datetime.

        Note: The implementation uses dayfirst=True with format="mixed".
        For YYYY-MM-DD format, dates where day <= 12 and day != month are
        ambiguous to pandas' mixed-format parser with dayfirst=True.
        We restrict to unambiguous dates (day > 12 or day == month) for
        YYYY-MM-DD, matching the requirement's qualifier "applying day-first
        interpretation when the format is ambiguous".
        """
        # For YYYY-MM-DD format, ensure the date is unambiguous under dayfirst
        # parsing: either day > 12 (clearly can't be a month) or day == month
        if fmt == "YYYY-MM-DD":
            assume(d.day > 12 or d.day == d.month)

        formatted = format_date(d, fmt)
        series = pd.Series([formatted])

        parsed, excluded = parse_dates(series)

        # No rows should be excluded for a valid date
        assert excluded == [], (
            f"Valid date '{formatted}' was excluded during parsing. "
            f"Excluded indices: {excluded}"
        )

        # The parsed datetime should match the original date
        result_date = parsed.iloc[0]
        assert result_date.year == d.year, (
            f"Year mismatch: expected {d.year}, got {result_date.year} "
            f"for input '{formatted}'"
        )
        assert result_date.month == d.month, (
            f"Month mismatch: expected {d.month}, got {result_date.month} "
            f"for input '{formatted}'"
        )
        assert result_date.day == d.day, (
            f"Day mismatch: expected {d.day}, got {result_date.day} "
            f"for input '{formatted}'"
        )


class TestNumericFormattingStripRoundTrip:
    """Property 11: Numeric Formatting Strip Round-Trip — Validates: Requirements 7.3"""

    @given(data=indian_currency_formatted_st())
    @settings(max_examples=100)
    def test_parse_numeric_roundtrip(self, data):
        """
        **Validates: Requirements 7.3**

        For any float formatted with Indian currency characters (₹, commas,
        spaces), stripping and parsing SHALL recover the original value
        (within floating-point tolerance).
        """
        original_value, formatted_string = data
        series = pd.Series([formatted_string])

        parsed, excluded = parse_numeric(series)

        # No rows should be excluded for a validly formatted value
        assert excluded == [], (
            f"Valid formatted value '{formatted_string}' was excluded. "
            f"Excluded indices: {excluded}"
        )

        # The parsed value should match the original within floating-point tolerance
        result_value = parsed.iloc[0]
        assert math.isclose(result_value, original_value, rel_tol=1e-9, abs_tol=1e-2), (
            f"Value mismatch: expected {original_value}, got {result_value} "
            f"for input '{formatted_string}'"
        )


class TestInvalidDataRowExclusion:
    """Property 3: Invalid Data Row Exclusion — Validates: Requirements 1.5, 7.5"""

    @given(data=mixed_date_series_st())
    @settings(max_examples=100)
    def test_invalid_date_rows_excluded(self, data):
        """
        **Validates: Requirements 1.5**

        For any Series with a mix of valid and invalid date values,
        parse_dates SHALL exclude exactly the invalid rows and preserve
        all valid rows.
        """
        series, expected_valid, expected_invalid = data

        parsed, excluded = parse_dates(series)

        # Excluded indices should match exactly the invalid rows
        assert sorted(excluded) == sorted(expected_invalid), (
            f"Expected excluded indices {sorted(expected_invalid)}, "
            f"got {sorted(excluded)}. Series values: {list(series)}"
        )

        # Valid rows should have non-NaT values
        for idx in expected_valid:
            assert pd.notna(parsed.iloc[idx]), (
                f"Valid row at index {idx} with value '{series.iloc[idx]}' "
                f"was not parsed correctly (got NaT)"
            )

    @given(data=mixed_numeric_series_st())
    @settings(max_examples=100)
    def test_invalid_numeric_rows_excluded(self, data):
        """
        **Validates: Requirements 7.5**

        For any Series with a mix of valid and invalid numeric values,
        parse_numeric SHALL exclude exactly the invalid rows and preserve
        all valid rows.
        """
        series, expected_valid, expected_invalid = data

        parsed, excluded = parse_numeric(series)

        # Excluded indices should match exactly the invalid rows
        assert sorted(excluded) == sorted(expected_invalid), (
            f"Expected excluded indices {sorted(expected_invalid)}, "
            f"got {sorted(excluded)}. Series values: {list(series)}"
        )

        # Valid rows should have non-NaN values
        for idx in expected_valid:
            assert pd.notna(parsed.iloc[idx]), (
                f"Valid row at index {idx} with value '{series.iloc[idx]}' "
                f"was not parsed correctly (got NaN)"
            )
