# Feature: portfolio-visualization, Property 12: Chronological Sort Invariant
"""
Property-based test for chronological sort invariant in the Portfolio Visualizer.

**Validates: Requirements 7.4**

Property 12: Chronological Sort Invariant
- For any DataFrame with valid End Date values, the output of validate_and_clean
  SHALL be sorted in ascending chronological order by End Date.
"""

from datetime import date, timedelta

import pandas as pd
import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from backend.utils.portfolio_visualizer import validate_and_clean


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Strategy: valid dates in the 2020-2030 range
valid_date_st = st.dates(
    min_value=date(2020, 1, 1),
    max_value=date(2030, 12, 31),
)

# Strategy: valid positive floats for balance/numeric values
valid_balance_st = st.floats(
    min_value=100.0,
    max_value=9_999_999.99,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))

# Strategy: valid numeric days (1-31)
valid_days_st = st.integers(min_value=1, max_value=31).map(float)

# Strategy: event type (including empty for non-event rows)
event_type_st = st.sampled_from(["DISBURSEMENT", "REPAYMENT", ""])


@st.composite
def valid_portfolio_dataframe_st(draw):
    """Generate a valid DataFrame with all 9 required columns in random date order.

    All values are valid and parseable. The dates are intentionally NOT sorted
    so we can verify that validate_and_clean sorts them.
    """
    # Generate between 3 and 15 rows
    num_rows = draw(st.integers(min_value=3, max_value=15))

    # Generate random (potentially unsorted) dates
    dates = draw(
        st.lists(valid_date_st, min_size=num_rows, max_size=num_rows)
    )

    # Build the DataFrame row by row
    rows = []
    for i in range(num_rows):
        start_date = dates[i]
        # End date is start_date + some days (1-30)
        days_offset = draw(st.integers(min_value=1, max_value=30))
        end_date = start_date + timedelta(days=days_offset)

        opening_balance = draw(valid_balance_st)
        principal_change = draw(
            st.floats(
                min_value=-50000.0, max_value=50000.0,
                allow_nan=False, allow_infinity=False
            ).map(lambda x: round(x, 2))
        )
        balance_after_event = round(opening_balance + principal_change, 2)
        days = float(days_offset)
        interest_accrued = draw(
            st.floats(
                min_value=0.0, max_value=10000.0,
                allow_nan=False, allow_infinity=False
            ).map(lambda x: round(x, 2))
        )
        closing_balance = round(balance_after_event + interest_accrued, 2)
        event_type = draw(event_type_st)

        rows.append({
            "Start Date": start_date.strftime("%Y-%m-%d"),
            "End Date": end_date.strftime("%Y-%m-%d"),
            "Opening Balance": opening_balance,
            "Principal Change": principal_change,
            "Balance After Event": balance_after_event,
            "Days": days,
            "Interest Accrued": interest_accrued,
            "Closing Balance": closing_balance,
            "Event Type": event_type,
        })

    df = pd.DataFrame(rows)
    return df


# ---------------------------------------------------------------------------
# Property Test
# ---------------------------------------------------------------------------


class TestChronologicalSortInvariant:
    """Property 12: Chronological Sort Invariant — Validates: Requirements 7.4"""

    @given(df=valid_portfolio_dataframe_st())
    @settings(max_examples=100)
    def test_output_sorted_by_end_date_ascending(self, df: pd.DataFrame):
        """
        **Validates: Requirements 7.4**

        For any DataFrame with valid End Date values, the output of
        validate_and_clean SHALL be sorted in ascending chronological
        order by End Date.
        """
        # Column map maps logical names to themselves since we control column names
        column_map = {
            "Start Date": "Start Date",
            "End Date": "End Date",
            "Opening Balance": "Opening Balance",
            "Principal Change": "Principal Change",
            "Balance After Event": "Balance After Event",
            "Days": "Days",
            "Interest Accrued": "Interest Accrued",
            "Closing Balance": "Closing Balance",
            "Event Type": "Event Type",
        }

        result = validate_and_clean(df.copy(), column_map)

        # The result should not be empty (all our data is valid)
        assert len(result) > 0, "validate_and_clean returned empty DataFrame for valid input"

        # Verify End Date column is sorted in ascending order
        end_dates = result["End Date"].tolist()
        for i in range(len(end_dates) - 1):
            assert end_dates[i] <= end_dates[i + 1], (
                f"End Date not sorted ascending at index {i}: "
                f"{end_dates[i]} > {end_dates[i + 1]}. "
                f"Full End Date sequence: {end_dates}"
            )
