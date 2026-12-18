"""Unit tests for the status rules alone (no DB, no HTTP)."""

import pytest

from app.services.status_rules import (
    InvalidStatusTransition,
    ParcelStatus as S,
    allowed_next_statuses,
    validate_transition,
)

VALID = [
    (S.PENDING, S.PACKED),
    (S.PACKED, S.SHIPPED),
    (S.SHIPPED, S.DELIVERED),
    (S.PENDING, S.CANCELLED),
    (S.PACKED, S.CANCELLED),
]

INVALID = [
    (S.PENDING, S.SHIPPED, "Cannot change status from PENDING to SHIPPED"),    # skip a step
    (S.PENDING, S.DELIVERED, "Cannot change status from PENDING to DELIVERED"),
    (S.PACKED, S.DELIVERED, "Cannot change status from PACKED to DELIVERED"),
    (S.PACKED, S.PENDING, "Cannot change status from PACKED to PENDING"),      # go back
    (S.SHIPPED, S.PACKED, "Cannot change status from SHIPPED to PACKED"),
    (S.SHIPPED, S.CANCELLED, "Cannot cancel a parcel that is SHIPPED"),        # cancel too late
    (S.DELIVERED, S.CANCELLED, "DELIVERED, which is a final status"),
    (S.DELIVERED, S.SHIPPED, "DELIVERED, which is a final status"),
    (S.CANCELLED, S.PENDING, "CANCELLED, which is a final status"),
    (S.PENDING, S.PENDING, "already PENDING"),                                 # no-op
]


@pytest.mark.parametrize("current,target", VALID)
def test_allowed_transitions_pass(current, target):
    validate_transition(current, target)  # must not raise


@pytest.mark.parametrize("current,target,reason", INVALID)
def test_forbidden_transitions_raise_with_reason(current, target, reason):
    with pytest.raises(InvalidStatusTransition, match=reason):
        validate_transition(current, target)


def test_final_statuses_have_no_next_status():
    assert allowed_next_statuses(S.DELIVERED) == []
    assert allowed_next_statuses(S.CANCELLED) == []


def test_next_statuses_list_forward_step_before_cancel():
    assert allowed_next_statuses(S.PENDING) == [S.PACKED, S.CANCELLED]
    assert allowed_next_statuses(S.PACKED) == [S.SHIPPED, S.CANCELLED]
    assert allowed_next_statuses(S.SHIPPED) == [S.DELIVERED]
