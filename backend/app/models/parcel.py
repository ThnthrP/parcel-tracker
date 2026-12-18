from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.services.status_rules import ParcelStatus

_STATUS_VALUES = ", ".join(f"'{s.value}'" for s in ParcelStatus)


class Parcel(Base):
    __tablename__ = "parcels"
    __table_args__ = (
        # The DB itself rejects unknown statuses, not only the API.
        CheckConstraint(f"status IN ({_STATUS_VALUES})", name="ck_parcels_status"),
        # The unique constraint blocks duplicates in the DB itself, even when
        # two requests arrive at the same time.
        UniqueConstraint("tracking_number", name="uq_parcels_tracking_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_number: Mapped[str] = mapped_column(String(50), nullable=False)
    sender_name: Mapped[str] = mapped_column(String(255), nullable=False)
    receiver_name: Mapped[str] = mapped_column(String(255), nullable=False)
    destination: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=ParcelStatus.PENDING.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
