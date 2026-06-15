# Feature: portfolio-visualization, Property 4: Loan Event Classification Correctness
# Feature: portfolio-visualization, Property 5: Unrecognized Event Type Exclusion
"""
Property-based tests for loan event identification in the Portfolio Visualizer.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

Property 4: Loan Event Classification Correctness
- A record SHALL be classified as a LoanEvent iff Principal Change is non-zero,
  with type determined by case-insensitive matching of the Event Type field
  against "DISBURSEMENT" and "REPAYMENT".

Property 5: Unrecognized Event Type Exclusion
- Events with unrecognized types SHALL be excluded from annotations.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from backend.utils.portfolio_visualizer import identify_events


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Recognized event types in various case forms
RECOGNIZED_TYPES = [
    "DISBURSEMENT",
    "REPAYMENT",
    "disbursement",
    "repayment",
    "Disbursement",
    "Repayment",
    "DiSbUrSeMeNt",
    "rEpAyMeNt",
]

# Unrecognized event types
UNRECOGNIZED_TYPES = [
    "TRANSFER",
    "UNKNOWN",
    "xyz",
    "PAYMENT",
    "WITHDRAWAL",
    "deposit",
    "Refund",
    "ADJUSTMENT",
    "",
    "DISBURSE",
    "REPAY",
]

recognized_type_st = st.sampled_from(RECOGNIZED_TYPES)
unrecognized_type_st = st.sampled_from(UNRECOGNIZED_TYPES)

# Generate dates within a reasonable range
date_st = st.datetimes(
    min_value=datetime(2020, 1, 1),
    max_value=datetime(2030, 12, 31),
)

# Non-zero principal change values
nonzero_principal_st = st.floats(
    min_value=-1_000_000, max_value=1_000_000,
    allow_nan=False, allow_infinity=False,
).filter(lambda x: x != 0.0)

# Closing balance values (positive floats)
closing_balance_st = st.floats(
    min_value=0.01, max_value=10_000_000,
    allow_nan=False, allow_infinity=False,
)


@st.composite
def event_dataframe_st(draw):
    """Generate a validated DataFrame with a mix of zero and non-zero Principal Change
    rows, with recognized event types for non-zero rows."""
    num_rows = draw(st.integers(min_value=1, max_value=20))

    dates = []
    principal_changes = []
    event_types = []
    closing_balances = []

    for _ in range(num_rows):
        dates.append(draw(date_st))
        # Mix of zero and non-zero principal changes
        is_event = draw(st.booleans())
        if is_event:
            principal_changes.append(draw(nonzero_principal_st))
            event_types.append(draw(recognized_type_st))
        else:
            principal_changes.append(0.0)
            event_types.append(draw(st.sampled_from(["", "DISBURSEMENT", "REPAYMENT"])))
        closing_balances.append(draw(closing_balance_st))

    df = pd.DataFrame({
        "End Date": pd.to_datetime(dates),
        "Principal Change": principal_changes,
        "Event Type": event_types,
        "Closing Balance": closing_balances,
    })
    return df


@st.composite
def mixed_event_type_dataframe_st(draw):
    """Generate a validated DataFrame where some rows have unrecognized event types
    and non-zero Principal Change."""
    num_recognized = draw(st.integers(min_value=0, max_value=10))
    num_unrecognized = draw(st.integers(min_value=1, max_value=10))

    dates = []
    principal_changes = []
    event_types = []
    closing_balances = []

    # Add rows with recognized event types
    for _ in range(num_recognized):
        dates.append(draw(date_st))
        principal_changes.append(draw(nonzero_principal_st))
        event_types.append(draw(recognized_type_st))
        closing_balances.append(draw(closing_balance_st))

    # Add rows with unrecognized event types and non-zero principal change
    for _ in range(num_unrecognized):
        dates.append(draw(date_st))
        principal_changes.append(draw(nonzero_principal_st))
        event_types.append(draw(unrecognized_type_st))
        closing_balances.append(draw(closing_balance_st))

    df = pd.DataFrame({
        "End Date": pd.to_datetime(dates),
        "Principal Change": principal_changes,
        "Event Type": event_types,
        "Closing Balance": closing_balances,
    })
    return df


# ---------------------------------------------------------------------------
# Property Tests
# ---------------------------------------------------------------------------


class TestLoanEventClassificationCorrectness:
    """Property 4: Loan Event Classification Correctness — Validates: Requirements 2.1, 2.2, 2.3"""

    @given(df=event_dataframe_st())
    @settings(max_examples=100)
    def test_nonzero_principal_with_recognized_type_produces_loan_event(self, df: pd.DataFrame):
        """
        **Validates: Requirements 1.2**

        A record SHALL be classified as a LoanEvent iff its Principal Change is
        non-zero AND its Event Type matches a recognized type. The event_type
        field SHALL be normalized to uppercase.
        """
        events = identify_events(df)

        # Determine which rows should produce events
        expected_event_rows = df[
            (df["Principal Change"] != 0)
            & (df["Event Type"].str.strip().str.upper().isin({"DISBURSEMENT", "REPAYMENT"}))
        ]

        # Number of events should match expected
        assert len(events) == len(expected_event_rows), (
            f"Expected {len(expected_event_rows)} events, got {len(events)}. "
            f"DataFrame had {len(df)} rows with {(df['Principal Change'] != 0).sum()} "
            f"non-zero Principal Change rows."
        )

        # Each event should have correct fields extracted from the source row
        for event, (idx, row) in zip(events, expected_event_rows.iterrows()):
            # Event type should be normalized to uppercase
            assert event.event_type == row["Event Type"].strip().upper(), (
                f"Expected event_type '{row['Event Type'].strip().upper()}', "
                f"got '{event.event_type}'"
            )
            # Date should match
            assert event.date == row["End Date"], (
                f"Expected date {row['End Date']}, got {event.date}"
            )
            # Amount should match Principal Change
            assert event.amount == row["Principal Change"], (
                f"Expected amount {row['Principal Change']}, got {event.amount}"
            )
            # Closing balance should match
            assert event.closing_balance == row["Closing Balance"], (
                f"Expected closing_balance {row['Closing Balance']}, "
                f"got {event.closing_balance}"
            )

    @given(df=event_dataframe_st())
    @settings(max_examples=100)
    def test_zero_principal_rows_do_not_produce_events(self, df: pd.DataFrame):
        """
        **Validates: Requirements 2.1**

        Records with Principal Change equal to zero SHALL NOT be classified
        as LoanEvents, regardless of their Event Type value.
        """
        events = identify_events(df)

        # Get all event dates+amounts for quick lookup
        event_dates_amounts = [(e.date, e.amount) for e in events]

        # No event should have amount == 0
        for event in events:
            assert event.amount != 0.0, (
                f"Found event with zero Principal Change: {event}"
            )


class TestUnrecognizedEventTypeExclusion:
    """Property 5: Unrecognized Event Type Exclusion — Validates: Requirements 2.4"""

    @given(df=mixed_event_type_dataframe_st())
    @settings(max_examples=100)
    def test_unrecognized_event_types_excluded_from_results(self, df: pd.DataFrame):
        """
        **Validates: Requirements 2.4**

        Events with Event Type values that do not case-insensitively match
        "DISBURSEMENT" or "REPAYMENT" SHALL be excluded from the annotations list.
        """
        events = identify_events(df)

        # All returned events must have recognized types (normalized to uppercase)
        for event in events:
            assert event.event_type in {"DISBURSEMENT", "REPAYMENT"}, (
                f"Event with unrecognized type '{event.event_type}' was not excluded."
            )

        # Count expected: rows with non-zero principal AND recognized type
        recognized_mask = (
            (df["Principal Change"] != 0)
            & (df["Event Type"].str.strip().str.upper().isin({"DISBURSEMENT", "REPAYMENT"}))
        )
        expected_count = recognized_mask.sum()

        assert len(events) == expected_count, (
            f"Expected {expected_count} events (only recognized types with non-zero "
            f"principal), got {len(events)}."
        )

    @given(df=mixed_event_type_dataframe_st())
    @settings(max_examples=100)
    def test_unrecognized_types_never_appear_in_output(self, df: pd.DataFrame):
        """
        **Validates: Requirements 2.4**

        No event in the output SHALL have an event_type that is not
        "DISBURSEMENT" or "REPAYMENT".
        """
        events = identify_events(df)

        unrecognized_in_output = [
            e for e in events
            if e.event_type not in {"DISBURSEMENT", "REPAYMENT"}
        ]

        assert len(unrecognized_in_output) == 0, (
            f"Found {len(unrecognized_in_output)} events with unrecognized types "
            f"in output: {[e.event_type for e in unrecognized_in_output]}"
        )


# Feature: portfolio-visualization, Property 7: Chart Dual Points for Loan Events
# ---------------------------------------------------------------------------
# Property 7: Chart Dual Points for Loan Events
# Chart data SHALL contain exactly two balance data points for each event date:
# the Opening Balance (before event) and the Closing Balance (after event).
# Non-event dates SHALL have exactly one data point (Closing Balance).
#
# **Validates: Requirements 4.4**
# ---------------------------------------------------------------------------

from backend.utils.portfolio_visualizer import build_chart_data, LoanEvent, ChartData


@st.composite
def chart_dataframe_with_events_st(draw):
    """Generate a validated DataFrame with some event rows (non-zero Principal Change,
    recognized Event Type) and some non-event rows for testing build_chart_data."""
    num_event_rows = draw(st.integers(min_value=1, max_value=8))
    num_non_event_rows = draw(st.integers(min_value=1, max_value=8))

    dates = []
    opening_balances = []
    principal_changes = []
    closing_balances = []
    event_types = []

    # Use unique dates to avoid ambiguity with multiple events on the same date
    base_date = datetime(2022, 1, 1)
    total_rows = num_event_rows + num_non_event_rows
    # Generate unique dates by offsetting by month
    all_offsets = draw(
        st.lists(
            st.integers(min_value=1, max_value=365 * 5),
            min_size=total_rows,
            max_size=total_rows,
            unique=True,
        )
    )
    all_offsets.sort()
    all_dates = [base_date + timedelta(days=offset) for offset in all_offsets]

    # Decide which rows are events vs non-events
    event_indices = set(draw(
        st.lists(
            st.integers(min_value=0, max_value=total_rows - 1),
            min_size=num_event_rows,
            max_size=num_event_rows,
            unique=True,
        ).filter(lambda x: len(x) == num_event_rows)
    ))

    running_balance = draw(st.floats(min_value=1000.0, max_value=500_000.0,
                                      allow_nan=False, allow_infinity=False))

    for i in range(total_rows):
        dates.append(all_dates[i])
        opening_balance = running_balance

        if i in event_indices:
            # Event row: non-zero principal change, recognized event type
            pc = draw(st.floats(min_value=1000.0, max_value=100_000.0,
                                allow_nan=False, allow_infinity=False))
            is_disbursement = draw(st.booleans())
            if is_disbursement:
                event_types.append("DISBURSEMENT")
                closing_bal = opening_balance + pc
            else:
                event_types.append("REPAYMENT")
                # Ensure closing balance stays positive
                pc = min(pc, opening_balance * 0.5)
                closing_bal = opening_balance - pc
            principal_changes.append(pc if is_disbursement else -pc)
            closing_balances.append(closing_bal)
        else:
            # Non-event row: zero principal change, closing balance = opening + interest
            principal_changes.append(0.0)
            interest = draw(st.floats(min_value=0.0, max_value=5000.0,
                                       allow_nan=False, allow_infinity=False))
            closing_bal = opening_balance + interest
            closing_balances.append(closing_bal)
            event_types.append("")

        opening_balances.append(opening_balance)
        running_balance = closing_bal

    df = pd.DataFrame({
        "End Date": pd.to_datetime(dates),
        "Opening Balance": opening_balances,
        "Principal Change": principal_changes,
        "Closing Balance": closing_balances,
        "Event Type": event_types,
    })
    # Sort by End Date ascending (as validate_and_clean would)
    df = df.sort_values(by="End Date", ascending=True).reset_index(drop=True)
    return df


class TestChartDualPointsForLoanEvents:
    """Property 7: Chart Dual Points for Loan Events — Validates: Requirements 4.4"""

    @given(df=chart_dataframe_with_events_st())
    @settings(max_examples=100)
    def test_event_dates_have_exactly_two_data_points(self, df: pd.DataFrame):
        """
        **Validates: Requirements 4.4**

        For each event date, there SHALL be exactly TWO entries in chart_data.dates
        with that date value.
        """
        events = identify_events(df)
        assume(len(events) > 0)

        chart_data = build_chart_data(df, events)

        # Count occurrences of each event date in chart_data.dates
        event_date_set = {e.date for e in events}
        for event_date in event_date_set:
            count = chart_data.dates.count(event_date)
            assert count == 2, (
                f"Event date {event_date} should appear exactly 2 times in "
                f"chart_data.dates, but appeared {count} times."
            )

    @given(df=chart_dataframe_with_events_st())
    @settings(max_examples=100)
    def test_non_event_dates_have_exactly_one_data_point(self, df: pd.DataFrame):
        """
        **Validates: Requirements 4.4**

        For non-event dates, there SHALL be exactly ONE entry in chart_data.dates.
        """
        events = identify_events(df)
        chart_data = build_chart_data(df, events)

        event_date_set = {e.date for e in events}

        # Get non-event dates from the DataFrame
        non_event_dates = set()
        for _, row in df.iterrows():
            end_date = row["End Date"]
            if end_date not in event_date_set:
                non_event_dates.add(end_date)

        for non_event_date in non_event_dates:
            count = chart_data.dates.count(non_event_date)
            assert count == 1, (
                f"Non-event date {non_event_date} should appear exactly 1 time in "
                f"chart_data.dates, but appeared {count} times."
            )

    @given(df=chart_dataframe_with_events_st())
    @settings(max_examples=100)
    def test_dual_points_are_opening_and_closing_balance(self, df: pd.DataFrame):
        """
        **Validates: Requirements 4.4**

        The two values for an event date SHALL be the Opening Balance and
        Closing Balance (in that order).
        """
        events = identify_events(df)
        assume(len(events) > 0)

        chart_data = build_chart_data(df, events)

        event_date_set = {e.date for e in events}

        for event_date in event_date_set:
            # Find all indices in chart_data.dates matching this event date
            indices = [
                i for i, d in enumerate(chart_data.dates)
                if d == event_date
            ]
            assert len(indices) == 2, (
                f"Expected 2 indices for event date {event_date}, got {len(indices)}"
            )

            # Get the corresponding row from the DataFrame
            row = df[df["End Date"] == event_date].iloc[0]
            expected_opening = float(row["Opening Balance"])
            expected_closing = float(row["Closing Balance"])

            # First value should be Opening Balance, second should be Closing Balance
            actual_first = chart_data.values[indices[0]]
            actual_second = chart_data.values[indices[1]]

            assert actual_first == expected_opening, (
                f"First data point for event date {event_date} should be "
                f"Opening Balance {expected_opening}, got {actual_first}"
            )
            assert actual_second == expected_closing, (
                f"Second data point for event date {event_date} should be "
                f"Closing Balance {expected_closing}, got {actual_second}"
            )
