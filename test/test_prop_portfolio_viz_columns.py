# Feature: portfolio-visualization, Property 1: Column Resolution Position Invariance
# Feature: portfolio-visualization, Property 2: Missing Column Error Completeness
"""
Property-based tests for column resolution in the Portfolio Visualizer.

**Validates: Requirements 1.2, 1.3**

Property 1: Column Resolution Position Invariance
- For any permutation of required column positions, the resolver SHALL identify
  all required columns correctly, producing the same logical-to-actual mapping
  regardless of column order.

Property 2: Missing Column Error Completeness
- For any DataFrame missing at least one required column, the resolver SHALL
  report an error that names every missing column.
"""

import logging
import logging.handlers
import random

import pandas as pd
import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from backend.utils.portfolio_visualizer import resolve_columns

# The required columns as specified in the design document
REQUIRED_COLUMNS = [
    "Start Date",
    "End Date",
    "Opening Balance",
    "Principal Change",
    "Balance After Event",
    "Days",
    "Interest Accrued",
    "Closing Balance",
    "Event Type",
]


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

def _apply_case_variation(name: str, variation: str) -> str:
    """Apply a case/whitespace variation to a column name."""
    if variation == "lower":
        return name.lower()
    elif variation == "upper":
        return name.upper()
    elif variation == "title":
        return name.title()
    elif variation == "leading_space":
        return "  " + name
    elif variation == "trailing_space":
        return name + "  "
    elif variation == "both_space":
        return "  " + name + "  "
    elif variation == "mixed_case":
        # Random mix of upper/lower per character (deterministic for given input)
        return "".join(
            c.upper() if i % 2 == 0 else c.lower() for i, c in enumerate(name)
        )
    else:
        return name  # original


# Strategy that generates a case/whitespace variation type
case_variation_st = st.sampled_from([
    "original",
    "lower",
    "upper",
    "title",
    "leading_space",
    "trailing_space",
    "both_space",
    "mixed_case",
])


@st.composite
def permuted_dataframe_st(draw):
    """Generate a DataFrame with all required columns in a random permutation,
    with random case/whitespace variations applied to the header names."""
    # Draw a permutation of column indices
    indices = list(range(len(REQUIRED_COLUMNS)))
    permuted = draw(st.permutations(indices))

    # Draw a case/whitespace variation for each column
    variations = draw(
        st.lists(case_variation_st, min_size=len(REQUIRED_COLUMNS), max_size=len(REQUIRED_COLUMNS))
    )

    # Build column names in the permuted order with variations
    columns = []
    for idx in permuted:
        col_name = REQUIRED_COLUMNS[idx]
        variation = variations[idx]
        columns.append(_apply_case_variation(col_name, variation))

    # Create a DataFrame with one dummy row (content doesn't matter for resolution)
    data = {col: [0] for col in columns}
    df = pd.DataFrame(data)
    return df


@st.composite
def missing_columns_st(draw):
    """Generate a subset of required columns to be missing (at least 1)."""
    # Draw a non-empty subset of indices to remove
    num_missing = draw(st.integers(min_value=1, max_value=len(REQUIRED_COLUMNS)))
    missing_indices = draw(
        st.lists(
            st.integers(min_value=0, max_value=len(REQUIRED_COLUMNS) - 1),
            min_size=num_missing,
            max_size=num_missing,
            unique=True,
        )
    )
    missing_names = [REQUIRED_COLUMNS[i] for i in missing_indices]
    present_names = [
        REQUIRED_COLUMNS[i]
        for i in range(len(REQUIRED_COLUMNS))
        if i not in missing_indices
    ]
    return missing_names, present_names


# ---------------------------------------------------------------------------
# Property Tests
# ---------------------------------------------------------------------------


class TestColumnResolutionPositionInvariance:
    """Property 1: Column Resolution Position Invariance — Validates: Requirements 1.2"""

    @given(df=permuted_dataframe_st())
    @settings(max_examples=100)
    def test_resolver_identifies_all_columns_regardless_of_order(self, df: pd.DataFrame):
        """
        **Validates: Requirements 1.2**

        For any permutation of required column positions (with case/whitespace
        variations), the resolver SHALL identify all required columns correctly.
        """
        column_map = resolve_columns(df, REQUIRED_COLUMNS)

        # Assert all required columns are mapped
        assert set(column_map.keys()) == set(REQUIRED_COLUMNS), (
            f"Expected all required columns to be mapped. "
            f"Got keys: {set(column_map.keys())}"
        )

        # Assert each mapped value is an actual column in the DataFrame
        for logical_name, actual_name in column_map.items():
            assert actual_name in df.columns, (
                f"Mapped column '{actual_name}' for logical name '{logical_name}' "
                f"is not in DataFrame columns: {list(df.columns)}"
            )

        # Assert the mapping is correct (normalized match)
        for logical_name, actual_name in column_map.items():
            assert logical_name.strip().lower() == actual_name.strip().lower(), (
                f"Logical name '{logical_name}' mapped to '{actual_name}' "
                f"but they don't match after normalization"
            )


class TestMissingColumnErrorCompleteness:
    """Property 2: Missing Column Error Completeness — Validates: Requirements 1.3"""

    @given(data=missing_columns_st())
    @settings(max_examples=100)
    def test_resolver_reports_all_missing_columns(self, data):
        """
        **Validates: Requirements 1.3**

        For any DataFrame missing at least one required column, the resolver
        SHALL report an error that names every missing column.
        """
        missing_names, present_names = data

        # Build a DataFrame with only the present columns
        df_data = {col: [0] for col in present_names}
        df = pd.DataFrame(df_data)

        # Use a custom log handler to capture error messages within each example
        captured_records = []
        handler = logging.handlers.MemoryHandler(capacity=100)
        handler.setLevel(logging.ERROR)

        # Attach to the portfolio_visualizer logger
        viz_logger = logging.getLogger("backend.utils.portfolio_visualizer")
        viz_logger.addHandler(handler)

        try:
            # The resolver should exit with SystemExit when columns are missing
            with pytest.raises(SystemExit) as exc_info:
                resolve_columns(df, REQUIRED_COLUMNS)

            # Verify exit code is non-zero
            assert exc_info.value.code == 1, (
                f"Expected exit code 1, got {exc_info.value.code}"
            )

            # Collect buffered log records
            captured_records = handler.buffer[:]
        finally:
            viz_logger.removeHandler(handler)
            handler.close()

        # Verify every missing column is named in the error log
        error_messages = " ".join(
            record.getMessage()
            for record in captured_records
            if record.levelno >= logging.ERROR
        )
        for missing_col in missing_names:
            assert missing_col in error_messages, (
                f"Missing column '{missing_col}' was not named in the error message. "
                f"Error output: {error_messages}"
            )
