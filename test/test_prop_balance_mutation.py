# Feature: loan-portfolio-enhancements, Property 9: Balance Mutation Correctness
"""
Property-based tests for balance mutation correctness in the Portfolio Calculation Engine.

**Validates: Requirements 5.3, 5.4**

Property 9: Balance Mutation Correctness
- For any opening principal P >= 0 and accrued interest I >= 0,
  capitalize(P, I) SHALL return P + I exactly.
- For any post-capitalization principal C and disbursement D > 0,
  the new principal SHALL equal C + D.
"""

from decimal import Decimal
from hypothesis import given, settings
from hypothesis.strategies import decimals

from backend.business_logic.portfolio_calc_engine import capitalize


# Strategy for non-negative monetary values (principal and interest)
non_negative_monetary = decimals(
    min_value=0,
    max_value=Decimal("999999999.99"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy for positive disbursement amounts
positive_disbursement = decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("999999999.99"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


class TestBalanceMutationCorrectness:
    """Property 9: Balance Mutation Correctness — Validates: Requirements 5.3, 5.4"""

    @given(principal=non_negative_monetary, accrued_interest=non_negative_monetary)
    @settings(max_examples=200)
    def test_capitalize_returns_principal_plus_interest(
        self, principal: Decimal, accrued_interest: Decimal
    ):
        """
        **Validates: Requirements 5.3**

        For any principal P >= 0 and accrued interest I >= 0,
        capitalize(P, I) returns P + I exactly.
        """
        result = capitalize(principal, accrued_interest)
        expected = Decimal(str(principal)) + Decimal(str(accrued_interest))
        assert result == expected, (
            f"capitalize({principal}, {accrued_interest}) = {result}, "
            f"expected {expected}"
        )

    @given(
        principal=non_negative_monetary,
        accrued_interest=non_negative_monetary,
        disbursement=positive_disbursement,
    )
    @settings(max_examples=200)
    def test_disbursement_adds_to_post_capitalization_principal(
        self,
        principal: Decimal,
        accrued_interest: Decimal,
        disbursement: Decimal,
    ):
        """
        **Validates: Requirements 5.4**

        For any post-capitalization principal C and disbursement D > 0,
        the new principal equals C + D.
        """
        # First capitalize: C = P + I
        post_cap = capitalize(principal, accrued_interest)
        expected_post_cap = Decimal(str(principal)) + Decimal(str(accrued_interest))
        assert post_cap == expected_post_cap

        # Then apply disbursement: new_principal = C + D
        # Disbursement is modeled as capitalize(C, D) per the engine's additive pattern
        new_principal = capitalize(post_cap, disbursement)
        expected_new = expected_post_cap + Decimal(str(disbursement))
        assert new_principal == expected_new, (
            f"After capitalization ({principal} + {accrued_interest} = {post_cap}), "
            f"adding disbursement {disbursement} gave {new_principal}, "
            f"expected {expected_new}"
        )
