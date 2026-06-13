"""
Loan status transition state machine.

Valid transitions:
    Pending    → Approved, Rejected
    Approved   → Active
    Active     → Delinquent, Default, Paid_Off
    Delinquent → Active, Default
    Rejected   → (terminal)
    Paid_Off   → (terminal)
    Default    → (terminal)
"""

from typing import Set

ALL_STATUSES: frozenset = frozenset({
    "Pending",
    "Approved",
    "Active",
    "Delinquent",
    "Default",
    "Paid_Off",
    "Rejected",
})

VALID_TRANSITIONS: dict[str, set] = {
    "Pending":    {"Approved", "Rejected"},
    "Approved":   {"Active"},
    "Active":     {"Delinquent", "Default", "Paid_Off"},
    "Delinquent": {"Active", "Default"},
    "Rejected":   set(),
    "Paid_Off":   set(),
    "Default":    set(),
}


def is_valid_transition(from_status: str, to_status: str) -> bool:
    """Return True if transitioning from from_status to to_status is allowed."""
    return to_status in VALID_TRANSITIONS.get(from_status, set())


def get_valid_next_statuses(current_status: str) -> Set[str]:
    """Return the set of valid next statuses for the given current status."""
    return VALID_TRANSITIONS.get(current_status, set())
