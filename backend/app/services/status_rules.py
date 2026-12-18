"""Parcel status rules, kept in one place.

PENDING -> PACKED -> SHIPPED -> DELIVERED
PENDING / PACKED -> CANCELLED
DELIVERED and CANCELLED are final.

To add or change a rule, edit ALLOWED_TRANSITIONS only: the API check, the
error messages and the buttons in the UI (via `allowed_next_statuses`) all
read from it.
"""

from enum import StrEnum


class ParcelStatus(StrEnum):
    PENDING = "PENDING"
    PACKED = "PACKED"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


ALLOWED_TRANSITIONS: dict[ParcelStatus, frozenset[ParcelStatus]] = {
    ParcelStatus.PENDING: frozenset({ParcelStatus.PACKED, ParcelStatus.CANCELLED}),
    ParcelStatus.PACKED: frozenset({ParcelStatus.SHIPPED, ParcelStatus.CANCELLED}),
    ParcelStatus.SHIPPED: frozenset({ParcelStatus.DELIVERED}),
    ParcelStatus.DELIVERED: frozenset(),
    ParcelStatus.CANCELLED: frozenset(),
}

# Order used to list next statuses (forward step first, CANCELLED last).
_DISPLAY_ORDER = list(ParcelStatus)


class InvalidStatusTransition(Exception):
    def __init__(self, current: ParcelStatus, target: ParcelStatus, message: str):
        self.current = current
        self.target = target
        super().__init__(message)


def allowed_next_statuses(current: ParcelStatus) -> list[ParcelStatus]:
    allowed = ALLOWED_TRANSITIONS[current]
    return [s for s in _DISPLAY_ORDER if s in allowed]


def is_final(status: ParcelStatus) -> bool:
    return not ALLOWED_TRANSITIONS[status]


def validate_transition(current: ParcelStatus, target: ParcelStatus) -> None:
    """Raise InvalidStatusTransition with a readable reason if the move is not allowed."""
    if target in ALLOWED_TRANSITIONS[current]:
        return

    if current == target:
        message = f"Parcel is already {current}."
    elif is_final(current):
        message = f"Parcel is {current}, which is a final status; it cannot be changed."
    elif target == ParcelStatus.CANCELLED:
        message = f"Cannot cancel a parcel that is {current}; only PENDING or PACKED parcels can be cancelled."
    else:
        allowed = ", ".join(allowed_next_statuses(current))
        message = f"Cannot change status from {current} to {target}. Allowed next status: {allowed}."

    raise InvalidStatusTransition(current, target, message)
