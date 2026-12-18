"""Database access for parcels. No business rules here, only queries."""

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.parcel import Parcel
from app.services.status_rules import ParcelStatus


class DuplicateTrackingNumber(Exception):
    pass


class ParcelRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, *, tracking_number: str, sender_name: str, receiver_name: str, destination: str) -> Parcel:
        parcel = Parcel(
            tracking_number=tracking_number,
            sender_name=sender_name,
            receiver_name=receiver_name,
            destination=destination,
            status=ParcelStatus.PENDING.value,
        )
        self.db.add(parcel)
        try:
            self.db.commit()
        except IntegrityError as exc:
            # The unique index on tracking_number catches duplicates, including
            # two requests racing each other.
            self.db.rollback()
            raise DuplicateTrackingNumber(tracking_number) from exc
        self.db.refresh(parcel)
        return parcel

    def get(self, parcel_id: int) -> Parcel | None:
        return self.db.get(Parcel, parcel_id)

    def list(
        self, *, status: ParcelStatus | None, search: str | None, offset: int, limit: int
    ) -> tuple[list[Parcel], int]:
        query = _filtered(select(Parcel), status, search)
        count_query = _filtered(select(func.count()).select_from(Parcel), status, search)

        total = self.db.scalar(count_query) or 0
        # id as a tie-breaker keeps the order stable between pages.
        items = self.db.scalars(
            query.order_by(Parcel.created_at.desc(), Parcel.id.desc()).offset(offset).limit(limit)
        ).all()
        return list(items), total

    def count_by_status(self, *, search: str | None) -> dict[str, int]:
        """{status: count} for the parcels that match `search` (all statuses, one query)."""
        query = _filtered(select(Parcel.status, func.count()).group_by(Parcel.status), None, search)
        return {status: count for status, count in self.db.execute(query).all()}

    def update_status_if_current(self, parcel_id: int, current: ParcelStatus, new: ParcelStatus) -> bool:
        """Change the status only if it is still `current` (optimistic check).

        Two requests that both read PENDING cannot both win: the second one
        updates 0 rows and the service reports a conflict.
        """
        result = self.db.execute(
            update(Parcel)
            .where(Parcel.id == parcel_id, Parcel.status == current.value)
            .values(status=new.value, updated_at=func.now())
        )
        self.db.commit()
        return result.rowcount == 1


def _filtered(query: Select, status: ParcelStatus | None, search: str | None) -> Select:
    """Add the WHERE clauses shared by the list and the status counts."""
    if status is not None:
        query = query.where(Parcel.status == status.value)
    if search:
        # Escape % and _ so they are matched literally, not as wildcards.
        term = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        query = query.where(
            or_(
                Parcel.tracking_number.ilike(pattern, escape="\\"),
                Parcel.sender_name.ilike(pattern, escape="\\"),
                Parcel.receiver_name.ilike(pattern, escape="\\"),
            )
        )
    return query
