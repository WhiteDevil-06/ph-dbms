# PH-DBMS Operations Dashboard

Responsive React dashboard for the post-harvest DBMS. The browser communicates
only with the FastAPI gateway; it never connects directly to MySQL or MongoDB.
All displayed operational data is clearly identified as simulated.

## Technology

- React 18 and TypeScript
- Vite and Tailwind CSS
- React Router DOM
- Axios
- TanStack Query
- Recharts and Lucide React

## Setup

Requirements: Node.js 20.19.x or 22.12+ and npm 10+. This branch was tested with Node 24.

From the repository root, start the backend using the project's documented
setup, then run:

```powershell
cd frontend
npm ci
npm run dev
```

The Vite server runs at `http://localhost:5173`. Its development proxy forwards
`/api` and `/health` to `http://localhost:8000`.

## Commands

```powershell
npm run dev
npm run typecheck
npm run lint
npm run build
npm run preview
```

`npm run build` runs the TypeScript project build before Vite bundles the app.

## API configuration and integration

The Axios client uses relative URLs by default. To direct requests to another
FastAPI origin, define `VITE_API_BASE_URL` in the frontend environment. Never
put credentials or database connection strings in frontend environment files.

Implemented by the backend and integrated by this frontend:

| Method | Path | Frontend behavior |
| --- | --- | --- |
| `GET` | `/health` | Backend connectivity indicator, refreshed every 30 seconds |
| `POST` / `GET` | `/api/v1/auth/*` | JWT login, server-side logout revocation, session profile, RBAC matrix, and admin audit logs |
| `GET` | `/api/v1/simulation/status` | Dataset counts, mode, and seed; refreshed and invalidated after mutations |
| `POST` | `/api/v1/simulation/generate` | Seed/scale/reset-first form with mutation feedback |
| `POST` | `/api/v1/simulation/reset` | Explicit confirmation dialog (`ADMIN` only); targets `SIMULATED_ONLY` |
| `GET` | `/api/v1/sessions`, `/sessions/{id}` | Paginated session explorer, filters, and detail drawer |
| `GET` | `/api/v1/tasks`, `/tasks/{id}` | Task queue list/board, filters, timeline, and detail drawer |
| `GET` | `/api/v1/detections`, `/detections/{id}` | MongoDB vision detections, filters, and SVG spatial bounding-box preview |
| `GET` | `/api/v1/operations` | Actuation records and duration distribution chart |
| `GET` | `/api/v1/decisions` | Autonomous decision audit table and rationale/input-reference modal |
| `GET` / `PATCH` | `/api/v1/system-events`, `/{id}` | System event diagnostics with Acknowledge/Resolve status updates |
| `GET` | `/api/v1/analytics/*` | Overview KPIs, produce class distribution, outcome mix, and cycle time charts |
| `POST` | `/api/v1/analytics/ai-summary` | On-demand Gemini review of simulated aggregates. Requires [backend configuration](../backend/README.md#6-gemini-summaries). |
| `GET` | `/api/v1/devices`, `/api/v1/models` | Registered hardware devices and AI model catalog |

## Pages

1. Overview / simulation status (KPIs, outcome mix, recent activity, simulation controls)
2. Sessions explorer
3. Task management (list, Kanban board, timeline, detail drawer)
4. Vision & detections (MongoDB observations + SVG spatial bounding-box preview)
5. Operations & actuation
6. Operational decisions
7. System events & diagnostics (with Acknowledge/Resolve actions)
8. Analytics & reporting
9. Equipment & AI model registry
10. Sign-in (`/login`) & Security / access control (`/security`)

All views display loading, empty, and error states, and the persistent simulation
banner and detections tracking notice remain visible as required.

## Structure

```text
src/
├── api/          # Axios client and FastAPI service functions
├── components/   # Shared UI and simulation controls
├── hooks/        # TanStack Query hooks
├── layouts/      # Responsive dashboard shell
├── pages/        # Overview and module integration-status pages
├── styles/       # Global styles and Tailwind entrypoint
└── types/        # Verified health and simulation response contracts
```
