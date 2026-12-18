# Mini Parcel & Status Tracker

A small web app to record parcels and track their status:
**PENDING → PACKED → SHIPPED → DELIVERED**, or **CANCELLED** before shipping.

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, TypeScript, Vite (served by nginx in Docker) |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Database / Cache | PostgreSQL 16, Redis 7 |
| Tests | pytest (51 tests), SQLite in memory + fakeredis |
| Tooling | Docker Compose, Git |

## Screenshots

<table>
  <tr>
    <td><img src="docs/screenshots/parcel-list.png" alt="Parcel list with status chips, and the status panel after a change"><br><sub>List with status chips, status panel, success toast</sub></td>
    <td><img src="docs/screenshots/errors.png" alt="Duplicate tracking number error under the field and as a toast"><br><sub>API errors shown under the field and as a toast</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/screenshots/filter.png" alt="List filtered by SHIPPED"><br><sub>Filter by status (<code>/?status=SHIPPED</code>): every chip keeps its count</sub></td>
  </tr>
</table>

---

## Run it

Requirements: Docker Desktop (with Docker Compose v2).

```bash
git clone https://github.com/ThnthrP/parcel-tracker.git
cd parcel-tracker
docker compose up --build
```

No `.env` file is needed: every setting has a default. To change one (ports,
DB password, cache TTL), copy `.env.example` to `.env` and edit it.

| URL | What |
|-----|------|
| http://localhost:3000 | Web app |
| http://localhost:8000/docs | Swagger UI (try every endpoint) |
| http://localhost:3000/api/docs | Same Swagger UI through the frontend's proxy |
| http://localhost:8000/health | API, PostgreSQL and Redis status |

Startup order is handled by health checks: PostgreSQL and Redis → backend
(runs `alembic upgrade head`, then starts) → frontend.

If port 3000 or 8000 is taken, set `FRONTEND_PORT` / `BACKEND_PORT` in `.env`.
PostgreSQL and Redis are not published to the host, so they never clash with
a local database.

Stop with `Ctrl+C`, or `docker compose down` (add `-v` to also delete the data).

---

## Run the unit tests

With the containers running:

```bash
docker compose exec backend pytest
```

Or without Docker (Python 3.11 or newer):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

The tests use SQLite in memory and `fakeredis`, so they need no running
services. 51 tests cover:

- `tests/test_status_rules.py`: every allowed and forbidden status change, with its error message
- `tests/test_parcels_api.py`: create (default PENDING, blank fields, duplicate tracking number), list (paging, last page, status filter, search, bad query), status counts, get by ID, 404s, and status changes through the API
- `tests/test_cache.py`: cache MISS then HIT, TTL set, cache cleared after a status change, cache kept after a rejected change, 404 not cached, API still working when Redis is down

---

## API

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/parcels` | Create a parcel. Status is always `PENDING` (a `status` in the body is ignored) |
| `GET` | `/parcels?page=1&page_size=10&status=PACKED&search=th12` | List, newest first. `status` and `search` (tracking no., sender or receiver, case-insensitive) are optional. `page_size` max 100 |
| `GET` | `/parcels/summary?search=th12` | Number of parcels per status, for the filter chips. Uses the same `search`, ignores `status` |
| `GET` | `/parcels/{id}` | One parcel, cached in Redis. Header `X-Cache: HIT` or `MISS` |
| `PATCH` | `/parcels/{id}/status` | Body `{"status": "PACKED"}` |
| `GET` | `/health` | Health check |

Every parcel in a response includes `allowed_next_statuses`, computed from the
same rules the API enforces. The UI shows only those buttons, so the rules
live in one place.

### Errors

All errors share one shape:

```json
{ "code": "INVALID_STATUS_TRANSITION",
  "message": "Cannot change status from PENDING to SHIPPED. Allowed next status: PACKED, CANCELLED." }
```

| HTTP | `code` | When |
|------|--------|------|
| 422 | `VALIDATION_ERROR` | Missing or blank field, bad tracking number, unknown status, bad page / page_size. Includes `errors: [{field, message}]` |
| 404 | `PARCEL_NOT_FOUND` | No parcel with that ID |
| 409 | `DUPLICATE_TRACKING_NUMBER` | Tracking number already used (case-insensitive: stored upper-case) |
| 409 | `INVALID_STATUS_TRANSITION` | The status change breaks the rules below |
| 409 | `STATUS_CHANGED_CONCURRENTLY` | Another request changed the status at the same moment |

409 is used for rule violations because the request is well formed but
conflicts with the parcel's **current state**; 422 is kept for input that is
invalid on its own.

### Status rules

```
PENDING ──► PACKED ──► SHIPPED ──► DELIVERED
   │           │
   └───────────┴──► CANCELLED
```

- One step forward at a time; no skipping and no going back
- `CANCELLED` only from `PENDING` or `PACKED`
- `DELIVERED` and `CANCELLED` are final

All rules are one dictionary, `ALLOWED_TRANSITIONS` in
`backend/app/services/status_rules.py`. Adding a status or rule means editing
that dictionary (plus the DB check constraint in a new migration if it is a
new status).

---

## Design notes

**Layers (similar to a NestJS module).** `routers/` (HTTP only) →
`services/` (business rules, caching) → `repositories/` (SQL only).
`dependencies.py` wires them with FastAPI's `Depends`, which is also how the
tests swap in SQLite and fakeredis.

**Redis cache (cache-aside) for `GET /parcels/{id}`.**
1. Read `parcel:{id}` from Redis; if found, return it (`X-Cache: HIT`)
2. Otherwise read PostgreSQL, store the JSON with a TTL (default 300 s), return it (`MISS`)
3. After a successful status change, delete the key, so the next read is fresh

The status change itself always reads PostgreSQL, never the cache, so a stale
cache entry can never let a forbidden change through. If Redis is down, the
API logs a warning and serves from PostgreSQL (short socket timeouts); the
`/health` endpoint reports `redis: unavailable`. The list endpoint is not
cached: it changes on every create or status change and is cheap with the
indexes below.

**Two requests changing the same parcel at once.** The update is conditional:
`UPDATE parcels SET status = :new WHERE id = :id AND status = :current`.
If another request already changed the status, 0 rows are updated and the API
returns a 409 instead of overwriting it. Tested against PostgreSQL by sending
10 identical status changes in parallel: exactly one succeeds, nine get 409.

**Data integrity in the database, not only in code.**
- Unique constraint on `tracking_number` (also catches two creates racing each other)
- Check constraint limiting `status` to the five values
- Indexes on `status` (filter) and `created_at` (sort)
- Schema changes go through Alembic migrations (`backend/alembic/versions/`)

**Input handling.** Pydantic trims whitespace, so `"   "` counts as empty.
Tracking numbers are 3–50 letters, digits or `-`, stored upper-case. The
frontend checks the same things for quick feedback, but the API is the source
of truth.

**List, paging and filters.** Paging, the status filter and search all run in
PostgreSQL (`LIMIT/OFFSET`, `WHERE`), so the browser only receives one page.
Status chips show the count for each status (`GET /parcels/summary`, one
`GROUP BY` query). The counts follow the search but not the selected status,
so every chip keeps its number while you switch between them. Page, status and
search are kept in the URL (`?status=PACKED&search=th&page=2`), so refresh,
back and a shared link keep the same view. Search waits 300 ms after the last
key before calling the API.

**Redis is only a cache** (`--save "" --appendonly no`, `maxmemory 64mb`,
`allkeys-lru`): nothing is written to disk, and when memory is full the least
recently used keys are dropped. Losing Redis loses no data.

**Frontend.** Loading states on the table (progress bar), form and status
buttons; success and error toasts with the API's message; field errors under
each input (including a duplicate tracking number); a confirm dialog before
cancelling; stale list requests are aborted when the user changes page or
filter quickly. In Docker, nginx serves the build and proxies `/api` to the
backend, so the browser talks to one origin and no CORS setup is needed.

---

## Project structure

```
parcel-tracker/
├── docker-compose.yml
├── .env.example
├── docs/screenshots/                # images used in this README
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt / requirements-dev.txt
│   ├── alembic/versions/0001_create_parcels.py
│   ├── app/
│   │   ├── main.py                 # app, CORS, error handlers, /health
│   │   ├── dependencies.py         # Depends() wiring (DB session, Redis, service)
│   │   ├── core/config.py          # settings from environment variables
│   │   ├── core/errors.py          # AppError + one error format
│   │   ├── db/session.py           # engine, session, Base
│   │   ├── models/parcel.py        # SQLAlchemy model
│   │   ├── schemas/parcel.py       # Pydantic request / response models
│   │   ├── routers/parcels.py      # HTTP endpoints
│   │   ├── services/status_rules.py    # the status rules
│   │   ├── services/parcel_service.py  # business logic
│   │   ├── repositories/parcel_repository.py  # SQL queries
│   │   └── cache/parcel_cache.py   # Redis cache-aside
│   └── tests/
└── frontend/
    ├── Dockerfile                  # build with Node, serve with nginx
    ├── nginx.conf                  # /api → backend
    └── src/
        ├── api/client.ts           # fetch wrapper + ApiError
        ├── types.ts
        ├── App.tsx                 # list state, paging, filter, search, toasts
        ├── urlState.ts             # list state in the URL + page-number helper
        └── components/             # ParcelTable, CreateParcelForm, ParcelDetail, StatusBadge, Toasts
```

---

## Local development without Docker (optional)

Run only PostgreSQL and Redis in Docker, with their ports published through a
local override file (Compose reads `docker-compose.override.yml` automatically;
keep it out of Git):

```yaml
# docker-compose.override.yml
services:
  db:
    ports: ["5436:5432"]
  redis:
    ports: ["6380:6379"]
```

```bash
docker compose up -d db redis

# backend
cd backend
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg://parcel:parcel@localhost:5436/parcel_db
export REDIS_URL=redis://localhost:6380/0
# PowerShell: $env:DATABASE_URL="..." and $env:REDIS_URL="..."
alembic upgrade head
uvicorn app.main:app --reload            # http://localhost:8000/docs

# frontend (another terminal)
cd frontend
npm install
npm run dev                              # http://localhost:5173, /api is proxied to :8000
```

---

## Notes and possible next steps

- No authentication, as the assignment does not ask for it
- IDs can skip a number after a rejected create (for example a duplicate
  tracking number): PostgreSQL hands out sequence values before the insert and
  does not take them back on rollback. `tracking_number` is the identifier
  people use; `id` is only a key
- A status history table (who changed what, when) would be the next feature;
  it fits in `ParcelService.update_status`
- The list could be cached too, with a version key bumped on every write, if
  it ever became a hot path
