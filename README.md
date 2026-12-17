# Stillroom — Hotel Housekeeping Operations Platform

Stillroom is a full-stack hotel housekeeping operations platform for managing room turnover, cleaning task assignments, guest request triage with human-approved AI assistance, and idempotent booking-event ingestion. PostgreSQL and FastAPI serve as the single source of truth for all room, task, and review state transitions.

## 1. Architecture & Design Decisions

### Backend Architecture

The backend (`backend/app/`) follows a layered architecture that keeps HTTP transport, validation, domain rules, and persistence isolated:

- **API Routers (`app/api/v1/`)**: `health`, `board`, `rooms`, `cleaners`, `tasks`, `guest_requests`, and `booking_events`. Routers parse validated inputs, delegate to services, and return Pydantic schemas.
- **Schemas (`app/schemas/`)**: Strict Pydantic v2 request/response models and OpenAPI contracts.
- **Services (`app/services/`)**: All operational state transitions, transaction boundaries, sorting rules, AI orchestration, and concurrency policies live here.
- **Domain & Models (`app/domain/`, `app/models/`)**: Explicit enums (`RoomStatus`, `TaskStatus`, `TaskType`, `GuestRequestStatus`, `ReviewDecision`, `CleaningPreference`, `BookingEventType`, `BookingEventStatus`, `ArrivalPriority`) and SQLAlchemy 2.0 models with PostgreSQL check constraints and indexes.
- **Repositories (`app/repositories/`)**: Encapsulated SQLAlchemy queries, `SELECT ... FOR UPDATE` row locks, and single-query board joins.
- **Integrations (`app/integrations/llm_provider.py`)**: Replaceable `LLMProvider` abstraction with a `GeminiLLMProvider` HTTP adapter and configurable timeout/confidence threshold.
- **Error Handling (`app/core/error_handlers.py`, `app/core/exceptions.py`)**: Global exception handlers normalize all errors into `{"error": {"code", "message", "details"}}` without leaking SQL, stack traces, or credentials.

### Database Entities & Relationships

- **`rooms`**: `id`, unique `room_number`, `status` (`OCCUPIED`, `DIRTY`, `READY`), nullable `arrival_date`, nullable `last_booking_event_at` (UTC), `created_at`, `updated_at`.
- **`cleaning_tasks`**: `id`, `room_id` FK (`rooms.id`), nullable `cleaner_id` FK (`cleaners.id`), `task_type`, `status` (`PENDING`, `IN_PROGRESS`, `COMPLETED`), `completed_at`, `created_at`, `updated_at`. Enforces partial unique index `uq_cleaning_tasks_active_room` (`WHERE status <> 'COMPLETED'`) so a room can have at most one active task at a time.
- **`cleaners`**: `id`, `name`, `active`, `created_at`, `updated_at`.
- **`guest_requests`**: `id`, `room_id` FK (`rooms.id`), `original_text` (immutable), `status`, nullable `review_decision`, nullable `clarification_question`, nullable JSONB `interpreted_data`, nullable `staff_notes`, `reviewed_at`, `created_at`, `updated_at`.
- **`booking_events`**: `id`, unique `event_id`, `room_id` FK (`rooms.id`), `event_type`, `occurred_at` (UTC), `processing_status` (`APPLIED`, `IGNORED_STALE`, `REJECTED_INVALID_STATE`), `received_at`.

### Core Workflows & Safety Invariants

- **Transactional Checkout & Task Creation**: `RoomService.apply_checkout` verifies `OCCUPIED -> DIRTY`, updates the room, and inserts exactly one `PENDING` `CHECKOUT_CLEAN` task in the same database transaction. Any failure rolls back both the room update and task insert. Completing a task requires an active assigned cleaner and atomically transitions the task to `COMPLETED` and the room to `READY`.
- **Arrival-Date Priority & Timezone Policy**: `BoardService` evaluates "today" using `HOTEL_TIMEZONE` (explicit IANA timezone via `zoneinfo.ZoneInfo`, defaulting to `UTC`, never silently inheriting the host OS timezone). `GET /api/v1/board` returns rooms in deterministic priority order: (1) `DIRTY` rooms arriving today, (2) `DIRTY` rooms by earliest future arrival, (3) other `DIRTY` rooms, (4) `OCCUPIED` rooms, (5) `READY` rooms, tie-broken by arrival date and room number. Only `DIRTY` rooms carry a non-null `arrival_priority` (`ARRIVING_TODAY`, `UPCOMING_ARRIVAL`, `NO_SCHEDULED_ARRIVAL`).
- **Booking-Event Idempotency & Out-of-Order Protection**: `POST /api/v1/booking-events` locks the room row (`SELECT ... FOR UPDATE`), checks `event_id` uniqueness (`200 DUPLICATE` for identical replays, `409 BOOKING_EVENT_CONFLICT` when `event_id` is reused with a different payload), and rejects delayed events (`occurred_at <= room.last_booking_event_at`) as persisted `IGNORED_STALE` records without mutating room or task state. A newer `CHECK_OUT` for an already `DIRTY` or `READY` room persists `REJECTED_INVALID_STATE` (`201` on first receipt, `200 DUPLICATE` on replay, `409 BOOKING_EVENT_CONFLICT` on changed payload) while preserving room status and tasks.
- **AI Interpretation & Human Review**: `GuestRequestService.interpret_guest_request` treats guest messages as untrusted data, validates structured model output against `GuestRequestInterpretation`, flags low-confidence (`< LLM_CONFIDENCE_THRESHOLD`) or ambiguous requests with `needs_clarification=true`, and preserves `original_text`. AI output never modifies rooms or cleaning tasks. Staff explicitly record `APPROVE`, `REJECT`, or `NEEDS_CLARIFICATION` decisions under row locking; `APPROVED` and `REJECTED` are terminal states (`409` on repeat).

### Frontend Architecture

The frontend (`frontend/src/`) uses a feature-based structure (`app/`, `components/ui/`, `features/rooms/`, `features/guest-requests/`, `services/`, `types/`, `lib/`, `styles/`) built on semantic design tokens in `src/styles/tokens.css`. Every action calls the backend API client (`src/services/apiClient.ts`) without optimistic mutations, re-fetching authoritative board or request state after changes.

## 2. Tech Stack & Trade-offs

| Layer | Choice | Rationale & Trade-off |
| :--- | :--- | :--- |
| Backend Framework | Python 3.12 + FastAPI + Pydantic v2 | Strong schema validation, dependency injection for mocked LLM tests, and automatic OpenAPI docs; simpler to reason about than microservices for a cohesive operational domain. |
| Persistence | PostgreSQL 16 + SQLAlchemy 2.0 + Alembic + `psycopg` v3 | Relational foreign keys, partial unique index (`uq_cleaning_tasks_active_room`), and `SELECT ... FOR UPDATE` enforce concurrency invariants in the database rather than fragile in-memory locks. |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS | Fast builds and strict typing. Routing uses a lightweight `window.history` matcher (`src/app/routes.ts`) instead of a larger router dependency, keeping bundle size small (`~200 KB` JS) while requiring an SPA rewrite rule in production hosting (`frontend/vercel.json`). |
| AI Integration | Vendor-agnostic `LLMProvider` + `httpx` Gemini adapter | Avoids heavy SDK lock-in and makes testing deterministic with injected fake providers; live interpretation requires a valid API key and safely falls back to human review (`503 LLM_PROVIDER_UNAVAILABLE` / manual review) when unconfigured or unavailable. |
| Priority Calculation | Server-side in `BoardService` | Prevents client/server clock drift and duplicated sorting rules by driving `arrival_priority` and ordering from `HOTEL_TIMEZONE` on the backend. |

## 3. Local Setup Instructions

### Prerequisites

- Docker Desktop (for PostgreSQL 16)
- Python 3.12+
- Node.js 20+ and npm

### Environment Variables

Copy `.env.example` to `.env` (or configure `backend/.env` and `frontend/.env`):

| Variable | Default / Example | Purpose |
| :--- | :--- | :--- |
| `POSTGRES_USER` | `stillroom` | Docker PostgreSQL username |
| `POSTGRES_PASSWORD` | `stillroom_dev_password` | Docker PostgreSQL password |
| `POSTGRES_DB` | `stillroom` | Docker PostgreSQL database name |
| `POSTGRES_PORT` | `5433` | Host port mapped to PostgreSQL container port `5432` |
| `DATABASE_URL` | `postgresql+psycopg://stillroom:stillroom_dev_password@localhost:5433/stillroom` | SQLAlchemy connection string (`postgres://` and `postgresql://` are automatically normalized to `postgresql+psycopg://`) |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed frontend origins |
| `ENVIRONMENT` | `development` | Runtime environment label |
| `HOTEL_TIMEZONE` | `UTC` | IANA timezone used to evaluate hotel "today" for arrival priority |
| `LLM_PROVIDER` | `none` | Set to `gemini` to enable live AI interpretation, or `none` for safe unavailable fallback |
| `LLM_API_KEY` | `""` | Gemini API key (required only when `LLM_PROVIDER=gemini`; never exposed to frontend) |
| `LLM_MODEL` | `gemini-2.5-flash` | Gemini model identifier |
| `LLM_TIMEOUT_SECONDS` | `15` | Upstream LLM request timeout in seconds |
| `LLM_CONFIDENCE_THRESHOLD` | `0.7` | Confidence threshold below which `needs_clarification` is forced `true` |
| `LLM_GEMINI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta` | Gemini API base URL |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL for Vite frontend |
| `VITE_API_TIMEOUT_MS` | `45000` | Frontend HTTP request timeout in ms |

**LLM Provider & Fallback Behavior**: When `LLM_PROVIDER=none` or `LLM_API_KEY` is blank, the application starts normally. Clicking **Run AI Interpretation** returns a standardized `503` error (`LLM_PROVIDER_UNAVAILABLE`), displays an informative banner explaining that AI interpretation is unavailable, preserves `original_text` unchanged, and keeps the full manual staff review workflow (`APPROVE`, `REJECT`, `NEEDS_CLARIFICATION`) operational.

### Startup Commands

1. **Start PostgreSQL 16**:
   ```bash
   docker compose up -d db
   ```
2. **Backend Setup, Migrations, Seed, and Server**:
   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   alembic upgrade head
   python -m app.db.seed
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend Setup and Dev Server**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. Open `http://localhost:5173`.

## 4. How to Run Tests

### Backend Tests, Coverage, and Migrations

Run against the running PostgreSQL 16 instance (integration tests use real PostgreSQL transactions/sessions, and LLM tests use mocked providers):

```bash
cd backend
alembic current
alembic heads
pytest
pytest --cov=app --cov-report=term-missing
```

### Frontend Tests, Type Check, and Production Build

```bash
cd frontend
npm test -- --run
npx tsc -b --noEmit
npm run build
```

## 5. API Endpoints

All endpoints return JSON and standardize error payloads as `{"error": {"code": "...", "message": "...", "details": [...]}}`.

| Method | Path | Description | Primary Status Codes |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Database connectivity health check | `200`, `503` |
| `GET` | `/api/v1/board` | Priority-sorted rooms with active task, cleaner summary, and `arrival_priority` | `200`, `500`, `503` |
| `GET` | `/api/v1/rooms` | List all rooms ordered by room number | `200`, `500`, `503` |
| `GET` | `/api/v1/rooms/{room_id}` | Fetch single room details | `200`, `404`, `422`, `503` |
| `POST` | `/api/v1/rooms/{room_id}/checkout` | Transition `OCCUPIED -> DIRTY` and create one `PENDING` task atomically | `200`, `404`, `409`, `422`, `503` |
| `GET` | `/api/v1/cleaners` | List active cleaners | `200`, `500`, `503` |
| `POST` | `/api/v1/tasks` | Create one `PENDING` cleaning task for a `DIRTY` room without an active task | `201`, `400`, `404`, `409`, `422`, `503` |
| `PATCH` | `/api/v1/tasks/{task_id}/assign` | Assign an active cleaner to an unassigned `PENDING` task | `200`, `400`, `404`, `409`, `422`, `503` |
| `POST` | `/api/v1/tasks/{task_id}/complete` | Complete assigned task and transition room `DIRTY -> READY` atomically | `200`, `404`, `409`, `422`, `503` |
| `POST` | `/api/v1/guest-requests` | Persist a new guest request (`room_id`, `original_text`) | `201`, `400`, `404`, `422`, `503` |
| `GET` | `/api/v1/guest-requests` | List guest requests with optional `status`, `room_id`, `limit`, `offset` | `200`, `422`, `500`, `503` |
| `GET` | `/api/v1/guest-requests/{request_id}` | Fetch single guest request by ID | `200`, `404`, `422`, `503` |
| `POST` | `/api/v1/guest-requests/{request_id}/interpret` | Run structured AI interpretation without altering `original_text` or status | `200`, `404`, `409`, `422`, `502`, `503` |
| `POST` | `/api/v1/guest-requests/{request_id}/decision` | Record staff decision (`APPROVE`, `REJECT`, `NEEDS_CLARIFICATION`) | `200`, `400`, `404`, `409`, `422`, `503` |
| `POST` | `/api/v1/guest-requests/{request_id}/review` | Legacy manual review endpoint (`REVIEWED`) preserved for compatibility | `200`, `400`, `404`, `409`, `422`, `503` |
| `POST` | `/api/v1/booking-events` | Idempotent, occurrence-time-ordered `CHECK_IN` / `CHECK_OUT` ingestion | `200`, `201`, `400`, `404`, `409`, `422`, `503` |

Interactive OpenAPI documentation is available locally at `http://localhost:8000/docs`.

## 6. Demo Credentials / Live URL

- **Authentication**: Stillroom does not use user accounts or login screens for this operational take-home workflow; no demo credentials are required.
- **Deployed URLs**:
  - Frontend Dashboard (Vercel): `https://stillroom-hotel-housekeeping.vercel.app/`
  - Guest Requests Inbox (Vercel): `https://stillroom-hotel-housekeeping.vercel.app/guest-requests`
  - Backend Health Check (Render): `https://stillroom-api-hvkq.onrender.com/api/v1/health`
- **Local URLs**:
  - Frontend Board: `http://localhost:5173/`
  - Guest Requests Inbox: `http://localhost:5173/guest-requests`
  - Backend Health Check: `http://localhost:8000/api/v1/health`
- **Deployment Configuration**:
  - **Backend + PostgreSQL (Render)**: [render.yaml](render.yaml) and [backend/Dockerfile](backend/Dockerfile) configure Python `3.12.3`, PostgreSQL 16, `alembic upgrade head`, idempotent `python -m app.db.seed`, Uvicorn startup, and `/api/v1/health` monitoring.
  - **Frontend (Vercel)**: [frontend/vercel.json](frontend/vercel.json) enables SPA routing for `/guest-requests` refreshes, built via `npm run build` (`dist` output) with `VITE_API_BASE_URL` pointing to the deployed Render API URL.
