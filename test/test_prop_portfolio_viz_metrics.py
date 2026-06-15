# Feature: portfolio-visualization, Property 6: Summary Metrics Algebraic Consistency
# Feature: portfolio-visualization, Property 8: Annotation Format Correctness
# Feature: portfolio-visualization, Property 9: Summary Metrics CSV Round-Trip
"""
Property-based tests for summary metrics computation, Indian currency formatting,
and CSV round-trip in the Portfolio Visualizer.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.7, 4.13, 5.3**

Property 6: Summary Metrics Algebraic Consistency
- Computed metrics SHALL satisfy the defined algebraic relationships:
  total_principal_disbursed == round(sum(Principal Change), 2)
  total_loan_events == count of non-zero Principal Change
  current_portfolio_value == round(last row Closing Balance, 2)
  total_interest_earned == round(cpv - tpd, 2)
  growth_pct == round(((cpv - tpd) / tpd) * 100, 2) if tpd != 0 else 0

Property 8: Annotation Format Correctness
- Formatted annotation SHALL contain Indian currency amount (₹ with Indian
  comma separators). Tests format_indian_currency for correctness.

Property 9: Summary Metrics CSV Round-Trip
- Writing SummaryMetrics to CSV and reading back SHALL produce equivalent values
  within floating-point tolerance.
"""

import io
import math
import re
import tempfile
from dataclasses import asdict

import pandas as pd
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from backend.utils.portfolio_visualizer import (
    compute_metrics,
    format_indian_currency,
    SummaryMetrics,
)


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Strategy for generating reasonable monetary floats (avoid extreme values
# that cause floating-point issues with round())
monetary_float_st = st.floats(
    min_value=-9_99_99_999.99,
    max_value=9_99_99_999.99,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))

# Strategy for positive monetary floats (for amounts)
positive_monetary_st = st.floats(
    min_value=0.01,
    max_value=9_99_99_999.99,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))

# Strategy for closing balance values (always positive and reasonable)
closing_balance_st = st.floats(
    min_value=100.00,
    max_value=99_99_99_999.99,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))


@st.composite
def metrics_dataframe_st(draw):
    """Generate a DataFrame with 'Principal Change' and 'Closing Balance' columns.

    All values are valid numeric (no NaN). The DataFrame has at least 1 row.
    Some rows have non-zero Principal Change (loan events), some may be zero.
    """
    num_rows = draw(st.integers(min_value=1, max_value=20))

    # Generate Principal Change values — mix of zeros and non-zeros
    principal_changes = []
    for _ in range(num_rows):
        # ~60% chance of being zero (non-event rows)
        is_zero = draw(st.booleans().filter(lambda b: True))
        if draw(st.integers(min_value=0, max_value=9)) < 6:
            principal_changes.append(0.0)
        else:
            principal_changes.append(draw(monetary_float_st.filter(lambda x: x != 0.0)))

    # Generate Closing Balance values (all positive, reasonable)
    closing_balances = [draw(closing_balance_st) for _ in range(num_rows)]

    df = pd.DataFrame({
        "Principal Change": principal_changes,
        "Closing Balance": closing_balances,
    })
    return df


@st.composite
def summary_metrics_st(draw):
    """Generate valid SummaryMetrics instances for CSV round-trip testing."""
    tpd = draw(monetary_float_st.filter(lambda x: x != 0.0))
    total_loan_events = draw(st.integers(min_value=0, max_value=100))
    cpv = draw(closing_balance_st)
    tie = round(cpv - tpd, 2)

    if tpd != 0:
        growth = round(((cpv - tpd) / tpd) * 100, 2)
    else:
        growth = 0.0

    return SummaryMetrics(
        total_principal_disbursed=tpd,
        total_loan_events=total_loan_events,
        current_portfolio_value=cpv,
        total_interest_earned=tie,
        portfolio_growth_percentage=growth,
    )


# Strategy for amounts to test format_indian_currency
format_amount_st = st.floats(
    min_value=-99_99_99_999.99,
    max_value=99_99_99_999.99,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))


# ---------------------------------------------------------------------------
# Property Tests
# ---------------------------------------------------------------------------


class TestSummaryMetricsAlgebraicConsistency:
    """Property 6: Summary Metrics Algebraic Consistency — Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.7"""

    @given(df=metrics_dataframe_st())
    @settings(max_examples=100)
    def test_total_principal_disbursed(self, df: pd.DataFrame):
        """
        **Validates: Requirements 3.1**

        Total Principal Disbursed SHALL equal round(sum(Principal Change), 2).
        """
        metrics = compute_metrics(df)
        expected = round(float(df["Principal Change"].sum()), 2)
        assert metrics.total_principal_disbursed == expected, (
            f"Expected total_principal_disbursed={expected}, "
            f"got {metrics.total_principal_disbursed}"
        )

    @given(df=metrics_dataframe_st())
    @settings(max_examples=100)
    def test_total_loan_events(self, df: pd.DataFrame):
        """
        **Validates: Requirements 3.2**

        Total Loan Events SHALL equal count of non-zero Principal Change.
        """
        metrics = compute_metrics(df)
        expected = int((df["Principal Change"] != 0).sum())
        assert metrics.total_loan_events == expected, (
            f"Expected total_loan_events={expected}, "
            f"got {metrics.total_loan_events}"
        )

    @given(df=metrics_dataframe_st())
    @settings(max_examples=100)
    def test_current_portfolio_value(self, df: pd.DataFrame):
        """
        **Validates: Requirements 3.3**

        Current Portfolio Value SHALL equal round(last row Closing Balance, 2).
        """
        metrics = compute_metrics(df)
        expected = round(float(df["Closing Balance"].iloc[-1]), 2)
        assert metrics.current_portfolio_value == expected, (
            f"Expected current_portfolio_value={expected}, "
            f"got {metrics.current_portfolio_value}"
        )

    @given(df=metrics_dataframe_st())
    @settings(max_examples=100)
    def test_total_interest_earned(self, df: pd.DataFrame):
        """
        **Validates: Requirements 3.4**

        Total Interest Earned SHALL equal round(CPV - TPD, 2).
        """
        metrics = compute_metrics(df)
        expected = round(metrics.current_portfolio_value - metrics.total_principal_disbursed, 2)
        assert metrics.total_interest_earned == expected, (
            f"Expected total_interest_earned={expected}, "
            f"got {metrics.total_interest_earned}"
        )

    @given(df=metrics_dataframe_st())
    @settings(max_examples=100)
    def test_portfolio_growth_percentage(self, df: pd.DataFrame):
        """
        **Validates: Requirements 3.5, 3.7**

        Portfolio Growth Percentage SHALL equal round(((CPV - TPD) / TPD) * 100, 2)
        when TPD != 0, or 0 when TPD == 0.
        """
        metrics = compute_metrics(df)
        tpd = metrics.total_principal_disbursed
        cpv = metrics.current_portfolio_value

        if tpd == 0:
            assert metrics.portfolio_growth_percentage == 0.0, (
                f"Expected growth=0 when TPD=0, got {metrics.portfolio_growth_percentage}"
            )
        else:
            expected = round(((cpv - tpd) / tpd) * 100, 2)
            assert metrics.portfolio_growth_percentage == expected, (
                f"Expected growth={expected}, got {metrics.portfolio_growth_percentage}"
            )


class TestAnnotationFormatCorrectness:
    """Property 8: Annotation Format Correctness — Validates: Requirements 4.13"""

    @given(amount=format_amount_st)
    @settings(max_examples=100)
    def test_format_indian_currency_has_rupee_prefix(self, amount: float):
        """
        **Validates: Requirements 4.13**

        Formatted Indian currency amount SHALL contain ₹ symbol.
        """
        result = format_indian_currency(amount)
        assert "₹" in result, (
            f"Expected ₹ symbol in formatted output '{result}' for amount {amount}"
        )

    @given(amount=format_amount_st)
    @settings(max_examples=100)
    def test_format_indian_currency_negative_prefix(self, amount: float):
        """
        **Validates: Requirements 4.13**

        Negative amounts SHALL be formatted with '-₹' prefix.
        Positive/zero amounts SHALL start with '₹'.
        """
        result = format_indian_currency(amount)
        if amount < 0:
            assert result.startswith("-₹"), (
                f"Negative amount {amount} should produce '-₹' prefix, got '{result}'"
            )
        else:
            assert result.startswith("₹"), (
                f"Non-negative amount {amount} should start with '₹', got '{result}'"
            )

    @given(amount=format_amount_st)
    @settings(max_examples=100)
    def test_format_indian_currency_two_decimal_places(self, amount: float):
        """
        **Validates: Requirements 4.13**

        Formatted output SHALL always have exactly 2 decimal places.
        """
        result = format_indian_currency(amount)
        # Should match pattern ending in .XX (two digits after decimal point)
        assert re.search(r'\.\d{2}$', result), (
            f"Expected 2 decimal places in '{result}' for amount {amount}"
        )

    @given(amount=st.floats(
        min_value=1000.0,
        max_value=99_99_99_999.99,
        allow_nan=False,
        allow_infinity=False,
    ).map(lambda x: round(x, 2)))
    @settings(max_examples=100)
    def test_format_indian_currency_comma_grouping(self, amount: float):
        """
        **Validates: Requirements 4.13**

        For amounts >= 1000, the formatted output SHALL contain at least one
        comma for Indian grouping (last 3 digits, then groups of 2).
        """
        result = format_indian_currency(amount)
        # Strip the ₹ prefix and decimal portion for comma check
        # The integer portion (between ₹ and .) should contain commas for values >= 1000
        match = re.search(r'₹([\d,]+)\.', result)
        assert match, (
            f"Could not parse integer portion from '{result}'"
        )
        int_portion = match.group(1)
        assert "," in int_portion, (
            f"Expected commas in integer portion '{int_portion}' for amount {amount} >= 1000"
        )

    @given(amount=st.floats(
        min_value=10000.0,
        max_value=99_99_99_999.99,
        allow_nan=False,
        allow_infinity=False,
    ).map(lambda x: round(x, 2)))
    @settings(max_examples=100)
    def test_format_indian_currency_last_group_three_digits(self, amount: float):
        """
        **Validates: Requirements 4.13**

        In Indian number formatting, the rightmost group (before decimal)
        SHALL always be exactly 3 digits for amounts >= 10,000.
        """
        result = format_indian_currency(amount)
        # Extract the integer portion between ₹ and .
        match = re.search(r'₹([\d,]+)\.', result)
        assert match, (
            f"Could not parse integer portion from '{result}'"
        )
        int_portion = match.group(1)
        # Split by comma — last group should be 3 digits
        groups = int_portion.split(",")
        if len(groups) > 1:
            assert len(groups[-1]) == 3, (
                f"Last comma group should be 3 digits, got '{groups[-1]}' "
                f"in '{int_portion}' for amount {amount}"
            )


class TestSummaryMetricsCSVRoundTrip:
    """Property 9: Summary Metrics CSV Round-Trip — Validates: Requirements 5.3"""

    @given(metrics=summary_metrics_st())
    @settings(max_examples=100)
    def test_csv_round_trip(self, metrics: SummaryMetrics):
        """
        **Validates: Requirements 5.3**

        Writing SummaryMetrics to CSV and reading back SHALL produce values
        equal to the original (within floating-point tolerance for monetary values).
        """
        # Write metrics to CSV format (as specified in requirements)
        csv_columns = [
            "Total Principal Disbursed",
            "Total Loan Events",
            "Current Portfolio Value",
            "Total Interest Earned",
            "Portfolio Growth Percentage",
        ]
        csv_data = {
            "Total Principal Disbursed": [metrics.total_principal_disbursed],
            "Total Loan Events": [metrics.total_loan_events],
            "Current Portfolio Value": [metrics.current_portfolio_value],
            "Total Interest Earned": [metrics.total_interest_earned],
            "Portfolio Growth Percentage": [metrics.portfolio_growth_percentage],
        }
        df_write = pd.DataFrame(csv_data, columns=csv_columns)

        # Write to CSV buffer
        csv_buffer = io.StringIO()
        df_write.to_csv(csv_buffer, index=False)

        # Read back from CSV buffer
        csv_buffer.seek(0)
        df_read = pd.read_csv(csv_buffer)

        # Assert values match within tolerance
        assert math.isclose(
            df_read["Total Principal Disbursed"].iloc[0],
            metrics.total_principal_disbursed,
            rel_tol=1e-9,
            abs_tol=0.01,
        ), (
            f"TPD mismatch: wrote {metrics.total_principal_disbursed}, "
            f"read {df_read['Total Principal Disbursed'].iloc[0]}"
        )

        assert df_read["Total Loan Events"].iloc[0] == metrics.total_loan_events, (
            f"Total Loan Events mismatch: wrote {metrics.total_loan_events}, "
            f"read {df_read['Total Loan Events'].iloc[0]}"
        )

        assert math.isclose(
            df_read["Current Portfolio Value"].iloc[0],
            metrics.current_portfolio_value,
            rel_tol=1e-9,
            abs_tol=0.01,
        ), (
            f"CPV mismatch: wrote {metrics.current_portfolio_value}, "
            f"read {df_read['Current Portfolio Value'].iloc[0]}"
        )

        assert math.isclose(
            df_read["Total Interest Earned"].iloc[0],
            metrics.total_interest_earned,
            rel_tol=1e-9,
            abs_tol=0.01,
        ), (
            f"TIE mismatch: wrote {metrics.total_interest_earned}, "
            f"read {df_read['Total Interest Earned'].iloc[0]}"
        )

        assert math.isclose(
            df_read["Portfolio Growth Percentage"].iloc[0],
            metrics.portfolio_growth_percentage,
            rel_tol=1e-9,
            abs_tol=0.01,
        ), (
            f"Growth mismatch: wrote {metrics.portfolio_growth_percentage}, "
            f"read {df_read['Portfolio Growth Percentage'].iloc[0]}"
        )
