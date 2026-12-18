from fastapi import APIRouter, Depends, Query, Response, status

from app.core.config import get_settings
from app.dependencies import get_parcel_service
from app.schemas.parcel import ErrorResponse, ParcelCreate, ParcelOut, ParcelPage, StatusSummary, StatusUpdate
from app.services.parcel_service import ParcelService
from app.services.status_rules import ParcelStatus

router = APIRouter(prefix="/parcels", tags=["parcels"])
settings = get_settings()

_errors = {
    404: {"model": ErrorResponse, "description": "Parcel not found"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}


@router.post(
    "",
    response_model=ParcelOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a parcel (status is always PENDING)",
    responses={409: {"model": ErrorResponse, "description": "Tracking number already exists"}, 422: _errors[422]},
)
def create_parcel(data: ParcelCreate, service: ParcelService = Depends(get_parcel_service)) -> ParcelOut:
    return service.create(data)


SearchQuery = Query(
    None, max_length=100, description="Part of a tracking number, sender or receiver name (case-insensitive)"
)


@router.get("", response_model=ParcelPage, summary="List parcels with pagination, status filter and search",
            responses={422: _errors[422]})
def list_parcels(
    status_filter: ParcelStatus | None = Query(None, alias="status", description="Filter by status"),
    search: str | None = SearchQuery,
    page: int = Query(1, ge=1),
    page_size: int = Query(settings.default_page_size, ge=1, le=settings.max_page_size),
    service: ParcelService = Depends(get_parcel_service),
) -> ParcelPage:
    return service.list(status=status_filter, search=_clean(search), page=page, page_size=page_size)


# Declared before "/{parcel_id}" so "summary" is not read as an ID.
@router.get("/summary", response_model=StatusSummary, summary="Number of parcels per status (for filter chips)",
            responses={422: _errors[422]})
def parcel_summary(
    search: str | None = SearchQuery, service: ParcelService = Depends(get_parcel_service)
) -> StatusSummary:
    return service.summary(search=_clean(search))


def _clean(search: str | None) -> str | None:
    return search.strip() or None if search else None


@router.get(
    "/{parcel_id}",
    response_model=ParcelOut,
    summary="Get one parcel (cached in Redis)",
    description="The `X-Cache` response header is `HIT` when the parcel came from Redis, `MISS` when it came from PostgreSQL.",
    responses=_errors,
)
def get_parcel(parcel_id: int, response: Response, service: ParcelService = Depends(get_parcel_service)) -> ParcelOut:
    parcel, hit = service.get(parcel_id)
    response.headers["X-Cache"] = "HIT" if hit else "MISS"
    return parcel


@router.patch(
    "/{parcel_id}/status",
    response_model=ParcelOut,
    summary="Change a parcel's status",
    description=(
        "Allowed: PENDING → PACKED → SHIPPED → DELIVERED, and PENDING/PACKED → CANCELLED. "
        "DELIVERED and CANCELLED are final. Other changes return 409 INVALID_STATUS_TRANSITION."
    ),
    responses={**_errors, 409: {"model": ErrorResponse, "description": "Status change not allowed"}},
)
def update_parcel_status(
    parcel_id: int, data: StatusUpdate, service: ParcelService = Depends(get_parcel_service)
) -> ParcelOut:
    return service.update_status(parcel_id, data.status)
