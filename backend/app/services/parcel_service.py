"""Business logic for parcels: validation of status changes, caching, paging."""

import math

from app.cache.parcel_cache import ParcelCache
from app.core.errors import AppError
from app.repositories.parcel_repository import DuplicateTrackingNumber, ParcelRepository
from app.schemas.parcel import ParcelCreate, ParcelOut, ParcelPage, StatusSummary
from app.services.status_rules import InvalidStatusTransition, ParcelStatus, validate_transition


class ParcelService:
    def __init__(self, repo: ParcelRepository, cache: ParcelCache):
        self.repo = repo
        self.cache = cache

    def create(self, data: ParcelCreate) -> ParcelOut:
        try:
            parcel = self.repo.create(**data.model_dump())
        except DuplicateTrackingNumber:
            raise AppError(
                409, "DUPLICATE_TRACKING_NUMBER", f"Tracking number {data.tracking_number} already exists."
            )
        return ParcelOut.model_validate(parcel)

    def list(self, *, status: ParcelStatus | None, search: str | None, page: int, page_size: int) -> ParcelPage:
        items, total = self.repo.list(
            status=status, search=search, offset=(page - 1) * page_size, limit=page_size
        )
        return ParcelPage(
            items=[ParcelOut.model_validate(p) for p in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=math.ceil(total / page_size) if total else 0,
        )

    def summary(self, *, search: str | None) -> StatusSummary:
        """Counts per status for the filter chips. Uses the same search as the
        list but ignores the status filter, so every chip keeps its number."""
        found = self.repo.count_by_status(search=search)
        counts = {s: found.get(s.value, 0) for s in ParcelStatus}  # zero for missing statuses
        return StatusSummary(total=sum(counts.values()), counts=counts)

    def get(self, parcel_id: int) -> tuple[ParcelOut, bool]:
        """Return (parcel, cache_hit)."""
        cached = self.cache.get(parcel_id)
        if cached is not None:
            return cached, True

        parcel = self.repo.get(parcel_id)
        if parcel is None:
            raise _not_found(parcel_id)
        out = ParcelOut.model_validate(parcel)
        self.cache.set(out)
        return out, False

    def update_status(self, parcel_id: int, target: ParcelStatus) -> ParcelOut:
        # Always read the DB here, never the cache: the rule check must use
        # the real current status.
        parcel = self.repo.get(parcel_id)
        if parcel is None:
            raise _not_found(parcel_id)

        current = ParcelStatus(parcel.status)
        try:
            validate_transition(current, target)
        except InvalidStatusTransition as exc:
            raise AppError(409, "INVALID_STATUS_TRANSITION", str(exc))

        if not self.repo.update_status_if_current(parcel_id, current, target):
            # Someone else changed the status between our read and our write.
            raise AppError(
                409, "STATUS_CHANGED_CONCURRENTLY", "The parcel status was just changed by another request. Reload and try again."
            )

        self.cache.invalidate(parcel_id)
        self.repo.db.refresh(parcel)
        return ParcelOut.model_validate(parcel)


def _not_found(parcel_id: int) -> AppError:
    return AppError(404, "PARCEL_NOT_FOUND", f"Parcel {parcel_id} not found.")
