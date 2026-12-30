# API Contract Specification (FastAPI REST Gateway)
**Owners**: Rahul (Backend Developer) & Ramcharan (Frontend Developer)

---

## 1. Gateway Principles
- **Base URL Prefix**: `/api/v1`
- **Format**: All requests and responses use `application/json; charset=utf-8`.
- **CORS Allowed Origins**: Configured in `.env` (default `http://localhost:5173`, `http://127.0.0.1:5173`).
- **Authentication & RBAC (DEC-08)**: All `/api/v1/*` operational endpoints (except `POST /api/v1/auth/login`) require `Authorization: Bearer <jwt>` signed with `HS256` (8-hour TTL). Two roles are enforced server-side: `ADMIN` and `OPERATOR`.
- **Data Provenance**: Every response object containing operational or simulated telemetry includes a `provenance` field (`"SIMULATED"` or `"MANUAL_TEST"`).

---

## 2. Standard Response Headers & Error Schemas

### Standard Error Response (HTTP 4xx / 5xx)
```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Task with ID 'tsk-12345' was not found.",
    "details": null,
    "timestamp": "2026-11-04T12:00:00Z"
  }
}
```

---

## 3. Endpoints Register

### 3.1 System Health and Status
- **`GET /health`**
  - **Description**: Returns actual real-time connectivity status of backend services and databases. Never returns fabricated "OK" status if databases are unreachable.
  - **Response 200 OK**:
    ```json
    {
      "status": "healthy",
      "timestamp": "2026-11-04T12:00:00Z",
      "version": "1.0.0",
      "data_source_mode": "SIMULATION",
      "services": {
        "mysql": "connected",
        "mongodb": "connected"
      }
    }
    ```

### 3.1A Authentication, JWT Sessions & RBAC (`/api/v1/auth`)
- **`POST /api/v1/auth/login`** (Public; brute-force rate-limited → `429`)
  - **Request Body**: `{ "username": "admin", "password": "<password>" }`
  - **Response 200 OK**: `{ "access_token", "token_type": "bearer", "expires_in": 28800, "expires_at", "user": { "user_id", "username", "full_name", "role", "is_active", "permissions", "provenance", "created_at" } }`
  - **Errors**: `401 Unauthorized` (generic `"Invalid username or password."`), `422 Unprocessable Entity`, `429 Too Many Requests`.
- **`POST /api/v1/auth/logout`** (`ADMIN` & `OPERATOR`)
  - **Description**: Revokes the caller's JWT `jti` server-side in MySQL `revoked_token` and records a `LOGOUT` audit event. Subsequent replays of the revoked token return `401 Unauthorized`.
- **`GET /api/v1/auth/me`** (`ADMIN` & `OPERATOR`)
  - **Description**: Returns the authenticated principal, role, granted permissions, `jti`, and `expires_at`.
- **`GET /api/v1/auth/permissions-matrix`** (`ADMIN` & `OPERATOR`)
  - **Description**: Returns the authoritative RBAC role differentiation matrix for `ADMIN` vs `OPERATOR`.
- **`GET /api/v1/auth/users`** (`ADMIN` only; `403` for `OPERATOR`)
  - **Description**: Returns registered accounts without `password_hash`.
- **`GET /api/v1/auth/audit-logs`** (`ADMIN` only; `403` for `OPERATOR`)
  - **Query Params**: `limit` (1–200, default 50).
  - **Description**: Returns recent `LOGIN_SUCCESS`, `LOGIN_FAILED`, `LOGOUT`, `ACCESS_DENIED`, and `RATE_LIMITED` records.

### 3.2 Simulation Engine Management (JWT Protected)
- **RBAC Rules**:
  - `GET /api/v1/simulation/status`: `ADMIN` & `OPERATOR` (`401` if unauthenticated)
  - `POST /api/v1/simulation/generate`: `ADMIN` (full), `OPERATOR` (`reset_first=false` only; `reset_first=true` returns `403 Forbidden`)
  - `POST /api/v1/simulation/reset`: `ADMIN` only (`403 Forbidden` for `OPERATOR`)
- **`GET /api/v1/simulation/status`**
  - **Description**: Returns current simulation configuration, active seed, and generated record totals.
  - **Response 200 OK**:
    ```json
    {
      "mode": "SIMULATED",
      "active_seed": 42,
      "counts": {
        "sessions": 10,
        "tasks": 60,
        "operations": 120,
        "detections": 350,
        "decisions": 60,
        "system_events": 18
      }
    }
    ```
- **`POST /api/v1/simulation/generate`**
  - **Description**: Trigger seeded deterministic record generation.
  - **Request Body**:
    ```json
    {
      "seed": 42,
      "scale": "demo",
      "reset_first": false
    }
    ```
  - **Response 201 Created**:
    ```json
    {
      "message": "Simulation data generated successfully.",
      "seed": 42,
      "scale": "demo",
      "records_created": {
        "sessions": 10,
        "tasks": 60,
        "operations": 120,
        "detections": 350,
        "decisions": 60,
        "system_events": 18
      }
    }
    ```
- **`POST /api/v1/simulation/reset`**
  - **Description**: Safely purges simulated records. Requires explicit confirmation header/body.
  - **Request Body**:
    ```json
    {
      "confirm_purge": true,
      "purge_target": "SIMULATED_ONLY"
    }
    ```

### 3.3 Sessions (`/api/v1/sessions`)
- **`GET /api/v1/sessions`**
  - **Query Params**: `status`, `environment`, `limit` (default 50), `offset` (default 0).
  - **Response 200 OK**: Array of session objects.
- **`GET /api/v1/sessions/{session_id}`**
  - **Response 200 OK**: Full session object including summary task and operation counts.

#### Session CRUD simulation

**SOURCE FACT** — An admin can demonstrate the full lifecycle on a disposable
simulated session. Both authenticated roles retain read access.
The dashboard uses the existing detail endpoint for every read and verification.
All paths below are relative to `/api/v1`.

| Method and path | Input | Expected result |
| --- | --- | --- |
| `POST /sessions` | JSON `{"seed":42,"notes":"Initial inspection"}` | 201 with the created session summary |
| `GET /sessions/{session_id}` | ID returned by POST | 200 with session detail |
| `PATCH /sessions/{session_id}` | JSON `{"notes":"Inspection verified"}` | 200 with updated summary |
| `DELETE /sessions/{session_id}?confirm_delete=true` | Explicit confirmation | 204 with no body |
| `GET /sessions/{session_id}` after deletion | Same ID | 404 |

**PROPOSAL** — Writes require ADMIN (401 without login, 403 for OPERATOR).
Only the seed (integer 0–2147483647, default 42) and notes (1–500 trimmed
characters) are accepted on create. Only notes may be patched. Invalid payloads
return 422, missing confirmation returns 400, and unknown IDs return 404.
The server generates a unique `crud-` ID and stamps `SIMULATED`. Only a demo
session can be edited or deleted (409 otherwise). Deletion rejects linked tasks,
decisions, detections or telemetry (409), and fails closed if MongoDB cannot
be checked (503). The simulation does not call the bulk reset endpoint.

### 3.4 Tasks (`/api/v1/tasks`)
- **`GET /api/v1/tasks`**
  - **Query Params**: `session_id`, `task_status`, `priority`, `task_type`, `limit`, `offset`.
  - **Response 200 OK**: Array of task objects.
- **`GET /api/v1/tasks/{task_id}`**
  - **Response 200 OK**: Detailed task object with linked operations and decision.

### 3.5 Detections (`/api/v1/detections`)

The session filter matches a literal, case-insensitive substring. Detection lists,
detection details and session details return HTTP 503 when MongoDB cannot provide
the required records or count. A successful empty list means the query ran and
found no matches.

- **`GET /api/v1/detections`**
  - **Query Params**: `session_id`, `class_label`, `min_confidence` (float 0.0-1.0), `limit` (default 50), `offset`.
  - **Response 200 OK**: Array of detection objects from MongoDB.
- **`GET /api/v1/detections/{detection_id}`**
  - **Response 200 OK**: Single detection document including bounding box and metadata.

### 3.6 Operations (`/api/v1/operations`)
- **`GET /api/v1/operations`**
  - **Query Params**: `task_id`, `device_id`, `operation_status`, `operation_type`, `limit`, `offset`.
  - **Response 200 OK**: Array of operation records from MySQL.

### 3.7 Decisions (`/api/v1/decisions`)
- **`GET /api/v1/decisions`**
  - **Query Params**: `session_id`, `task_id`, `decision_type`, `limit`, `offset`.
  - **Response 200 OK**: Array of decision records with `rationale`.

### 3.8 System Events (`/api/v1/system-events`)
- **`GET /api/v1/system-events`**
  - **Query Params**: `event_type`, `resolution_status`, `device_id`, `limit`, `offset`.
  - **Response 200 OK**: Array of system event records.
- **`PATCH /api/v1/system-events/{event_id}`**
  - **Request Body**:
    ```json
    {
      "resolution_status": "RESOLVED"
    }
    ```
  - **Response 200 OK**: Updated system event record.

### 3.9 Analytics and Summaries (`/api/v1/analytics`)
Analytics include only records tagged `SIMULATED`. The open-event count includes
both `OPEN` and `ACKNOWLEDGED`. A batch is a simulated session with at least one
simulated operation. Trends are ordered by session start time and then session ID.
Overview and produce-class requests return HTTP 503 when MongoDB is unavailable.
A successful query against an empty collection returns zero detections.

- **`POST /api/v1/analytics/ai-summary`** (ADMIN and OPERATOR, no request body)
  - Generates a Google Gemini summary on demand. The backend sends numeric aggregates,
    simulator categories and up to 12 recent batch metrics. The batch count covers
    all eligible sessions. Identifiers and event descriptions stay local.
  - HTTP 200 returns `headline`, `overview`, three lists of strings (`positives`,
    `concerns`, `recommendations`), `provider`, `model_name`, UTC `generated_at`,
    `provenance` (`SIMULATED`) and `data_snapshot`. The snapshot contains integer
    counts for `sessions`, `operations`, `detections` and `open_events`, plus
    `success_rate` as a percentage or null when no operations exist.
  - Errors use a string `detail`. HTTP 400 indicates an empty dataset, 401 missing
    or invalid authentication, 429 provider throttling, 502 provider errors or
    invalid output, 503 unavailable detection data or disabled/missing configuration,
    and 504 a provider timeout. An unavailable detection store prevents generation.

- **`GET /api/v1/analytics/overview`**
  - **Response 200 OK**: Aggregated counts for dashboard KPI cards.
- **`GET /api/v1/analytics/produce-classes`**
  - **Response 200 OK**: Distribution of produce grades (`GRADE_A`, `GRADE_B`, `BLEMISHED`, etc.) across detections.
- **`GET /api/v1/analytics/operation-outcomes`**
  - **Response 200 OK**: Success, failure, and timeout ratios by operation type.

### 3.10 Equipment & Models (`/api/v1/devices`, `/api/v1/models`)
- **`GET /api/v1/devices`**: Returns list of physical handling devices and cameras.
- **`GET /api/v1/models`**: Returns list of registered AI models and versions.

