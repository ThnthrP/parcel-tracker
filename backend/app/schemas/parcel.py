from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field

from app.services.status_rules import ParcelStatus, allowed_next_statuses

# Spaces are trimmed first, so "   " counts as empty and is rejected.
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
TrackingNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, min_length=3, max_length=50, pattern=r"^[A-Za-z0-9-]+$"
    ),
]


class ParcelCreate(BaseModel):
    tracking_number: TrackingNumber = Field(examples=["TH1234567890"])
    sender_name: NonEmptyStr = Field(examples=["Somchai Jaidee"])
    receiver_name: NonEmptyStr = Field(examples=["Suda Rakdee"])
    destination: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ] = Field(examples=["99/1 Sukhumvit Rd, Bangkok 10110"])
    # No `status` field: a new parcel is always PENDING (extra fields are ignored).


class StatusUpdate(BaseModel):
    status: ParcelStatus


class ParcelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tracking_number: str
    sender_name: str
    receiver_name: str
    destination: str
    status: ParcelStatus
    created_at: datetime
    updated_at: datetime

    @computed_field  # sent to the UI so it shows only the buttons that are allowed
    @property
    def allowed_next_statuses(self) -> list[ParcelStatus]:
        return allowed_next_statuses(self.status)


class ParcelPage(BaseModel):
    items: list[ParcelOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class StatusSummary(BaseModel):
    total: int
    counts: dict[ParcelStatus, int]


class ErrorResponse(BaseModel):
    code: str
    message: str
    errors: list[dict] | None = None
