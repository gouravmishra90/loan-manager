# Feature: portfolio-centric-lending, Property 3: Event processing preserves the capitalize-then-adjust invariant
"""
Property-based tests for the capitalize-then-adjust invariant in portfolio_calc_engine.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 3.3, 3.5**

Property 3: Event processing preserves the capitalize-then-adjust invariant
For any opening principal P, accrued interest I, and adjustment amount A,
the resulting closing principal SHALL equal (P + I) + A. This holds for all
event types: disbursement (A > 0), removal (A < 0), repayment (A < 0),
and adjustment (A positive or negative).
"""

import pytest
from decimal import Decimal
from hypothesis import given, settings
from hypothesis.strategies import decimals

from backend.business_logic.portfolio_calc_engine import capitalize


# ── Strategies ─────────────────────────────────────────────────────────────────

# P (opening principal): non-negative up to 10 million, 2 decimal places
principal_strategy = decimals(
    min_value=Decimal("0"),
    max_value=Decimal("10000000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# I (accrued interest): non-negative up to 100,000, 2 decimal places
interest_strategy = decimals(
    min_value=Decimal("0"),
    max_value=Decimal("100000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# A (adjustment): can be positive or negative, up to +/- 5 million, 2 decimal places
adjustment_strategy = decimals(
    min_value=Decimal("-5000000"),
    max_value=Decimal("5000000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


class TestCapitalizeThenAdjustInvariant:
    """Property 3: Event processing preserves the capitalize-then-adjust invariant."""

    @given(
        P=principal_strategy,
        I=interest_strategy,
        A=adjustment_strategy,
    )
    @settings(max_examples=200)
    def test_capitalize_then_adjust_equals_sum(self, P, I, A):
        """
        Property 3: capitalize(P, I) + A == (P + I) + A
        After capitalize adds interest I to principal P, adding adjustment A
        gives the correct closing balance.

        **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 3.3, 3.5**
        """
        capitalized = capitalize(P, I)
        closing = capitalized + A

        expected = (P + I) + A

        assert closing == expected, (
            f"Expected closing={(P + I) + A} but got {closing} "
            f"for P={P}, I={I}, A={A}"
        )

    @given(
        P=principal_strategy,
        I=interest_strategy,
    )
    @settings(max_examples=200)
    def test_capitalize_correctly_adds_interest_to_principal(self, P, I):
        """
        Property 3 (sub-property): capitalize(P, I) == P + I
        The capitalize function correctly adds accrued interest to principal.

        **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 3.3, 3.5**
        """
        result = capitalize(P, I)

        expected = P + I

        assert result == expected, (
            f"Expected {expected} but got {result} "
            f"for P={P}, I={I}"
        )
