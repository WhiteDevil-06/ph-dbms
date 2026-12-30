# Intelligent Data Management and Operational Analytics for Autonomous Post-Harvest Material Handling Systems

[![Project Phase](https://img.shields.io/badge/Phase-Prototype_Simulation-orange.svg)]()
[![License](https://img.shields.io/badge/License-Academic_Research-blue.svg)]()

## 1. Executive Summary

This project implements a dedicated data management, persistence, operational monitoring, and analytics layer for an autonomous post-harvest agricultural material handling robotics system. 

In automated post-harvest operations, agricultural produce is picked, inspected, sorted, and routed through autonomous platforms and manipulators. The robotic workflow proceeds as follows:

```text
Vision Module → Object Detection → Localization → Decision Logic → Navigation → Manipulation → Verification
```

### The System Boundary
The **Post-Harvest DBMS** is strictly an **operational analytics and persistence subsystem**. 
- **It is NOT the robot's real-time command-and-control system.**
- It does **not** perform motor driving, manipulator trajectory planning, or safety-critical hardware interrupts.
- It **captures, indexes, and analyzes** operational records, decisions, detection metadata, system events, and equipment status.

> [!IMPORTANT]
> **Simulation-Only Phase**: The physical robotic hardware is actively under construction. For this implementation phase, all operational data is supplied by an internal, deterministic **Simulated Data Generator**. No live field connections or real robot hardware telemetry are active. All simulated records carry explicit provenance indicators.

---

## 2. Project Team and Module Ownership

| Name | Role | Core Ownership | Role Brief |
| :--- | :--- | :--- | :--- |
| **Rakshith Raghavendra** | Project Lead & Database Architect | Architecture oversight, ER model, Relational Schema (MySQL 8.4), Migrations, Decision Log | [.agents/roles/RAKSHITH_RAGHAVENDRA.md](.agents/roles/RAKSHITH_RAGHAVENDRA.md) |
| **Ramcharan** | Frontend & Dashboard Developer | React (Vite/TS/Tailwind) Dashboard, UI State, Recharts Visualizations, API consumption | [.agents/roles/RAMCHARAN.md](.agents/roles/RAMCHARAN.md) |
| **Rahul** | Backend & Database Integration | FastAPI Backend, MySQL & MongoDB Repositories, Pydantic Schemas, Simulator Integration | [.agents/roles/RAHUL.md](.agents/roles/RAHUL.md) |

---

## 3. High-Level Architecture

```text
[ Seeded Data Simulator / Test Harness ]
                   ↓ (Deterministic Seeded Records)
       [ FastAPI Application Layer (:8000) ]
        ├── JWT Auth, RBAC (ADMIN / OPERATOR) & Audit Log
        ├── Validation, Operational & Analytics Services
        ├── MySQL SQLAlchemy Repository  ──→  [ MySQL 8.4 LTS ] (Sessions, Tasks, Operations, Decisions, Devices, AI Models, Events, Auth)
        └── MongoDB PyMongo Repository   ──→  [ MongoDB 8.0 ]   (Detections, AI Inference Metadata, Telemetry Logs)
                   ↓ (REST HTTP/JSON API + Bearer JWT)
       [ React / TypeScript Dashboard (:5173) ]
        ├── Overview KPIs, Simulation Controls & Outcome Mix
        ├── Sessions, Tasks (List/Kanban), Operations & Decisions
        ├── Detections (SVG Spatial Preview), System Events (PATCH Resolve)
        ├── Analytics (Recharts), Equipment & AI Model Registry
        ├── Security & Access Control (/security)
        └── Persistent "SIMULATION DATA ACTIVE" Banner
```

---

## 4. Documentation Index

Comprehensive documentation is organized inside `docs/`:

- **Project Foundations**:
  - [PROJECT_CONTEXT.md](docs/project/PROJECT_CONTEXT.md): System context, operational background, and boundaries.
  - [SCOPE_AND_OBJECTIVES.md](docs/project/SCOPE_AND_OBJECTIVES.md): Project goals, deliverables, and out-of-scope boundaries.
  - [REQUIREMENTS.md](docs/project/REQUIREMENTS.md): Functional and non-functional specifications.
  - [DASHBOARD_SPECIFICATION.md](docs/project/DASHBOARD_SPECIFICATION.md): UI pages, layout, and component specifications.
- **Architecture & Technology**:
  - [SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md): Multi-tier architecture and data flows.
  - [TECH_STACK.md](docs/architecture/TECH_STACK.md): Pinned stack, environment compatibility, and justification.
  - [ARCHITECTURE_AUDIT.md](docs/architecture/ARCHITECTURE_AUDIT.md): Detailed audit of source diagrams and discrepancies.
- **Database & Data Modeling**:
  - [DIAGRAM_INVENTORY.md](docs/diagrams/DIAGRAM_INVENTORY.md): Source diagram inventory and checksums.
  - [ER_TO_RELATIONAL_MAPPING.md](docs/database/ER_TO_RELATIONAL_MAPPING.md): Detailed entity and relationship mapping.
  - [DATA_OWNERSHIP_MATRIX.md](docs/database/DATA_OWNERSHIP_MATRIX.md): SQL vs NoSQL store allocation matrix.
  - [MYSQL_DESIGN.md](docs/database/MYSQL_DESIGN.md): Relational tables, indexes, constraints, and audit log.
  - [MONGODB_DESIGN.md](docs/database/MONGODB_DESIGN.md): Document collections, JSON schemas, and indexing.
- **Interfaces, Security & Operations**:
  - [API_CONTRACT.md](docs/api/API_CONTRACT.md): FastAPI REST endpoints, schemas, and error responses.
  - [SIMULATION_SPEC.md](docs/simulation/SIMULATION_SPEC.md): Deterministic generator logic, states, and scenarios.
  - [SECURITY_AND_VALIDATION_PROOF.md](docs/security/SECURITY_AND_VALIDATION_PROOF.md): JWT, RBAC, revocation, and validation report.
  - [DECISION_LOG.md](docs/decisions/DECISION_LOG.md): Architectural and schema decisions log.
  - [TEAM_RESPONSIBILITIES.md](docs/team/TEAM_RESPONSIBILITIES.md): Role boundaries and collaboration workflow.

---

## 5. Local Setup & Quickstart

See [TECH_STACK.md](docs/architecture/TECH_STACK.md) for full environmental prerequisite instructions.

Use Node.js 22.12 or newer for the dashboard. After pulling dependency changes,
rebuild the backend and run `npm ci` in `frontend` before starting Vite.

The development defaults are for local simulation. Outside development and tests,
set a private JWT secret of at least 32 characters, both seed account passwords
and the MySQL and MongoDB passwords. Changing seed credentials does not rotate
existing accounts. Local Python accepts explicit `DATABASE_URL` and `MONGODB_URI`
overrides. Compose builds the addresses from the individual database settings.

### Option A: Docker Compose (Recommended — MySQL + MongoDB + FastAPI)
1. Start **Docker Desktop**, then build and start the database and backend containers:
   ```powershell
   docker compose up --build -d
   docker compose ps
   ```
   - MySQL 8.4 initializes schema, device/AI model seeds, and auth tables automatically on a fresh volume (`localhost:3306`).
   - MongoDB 8.0 creates `$jsonSchema`-validated `detections` and `telemetry_logs` collections and indexes (`localhost:27017`).
   - FastAPI runs at `http://localhost:8000` (Swagger UI: `http://localhost:8000/docs`, Health check: `http://localhost:8000/health`).
2. Start the React dashboard in a second terminal:
   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```
   - Open `http://localhost:5173` (Vite proxies `/api` and `/health` to `http://localhost:8000`).
   - Sign in using your configured `ADMIN` or `OPERATOR` credentials (`DEFAULT_ADMIN_PASSWORD` / `DEFAULT_OPERATOR_PASSWORD` in `.env` or [config.py](backend/app/core/config.py)), then open **Simulation controls** on Overview to generate a dataset.

### Option B: Local Python `.venv` + Docker Databases
```powershell
# Start only MySQL and MongoDB in Docker
docker compose up -d mysql mongodb

# Create and activate Python virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install backend dependencies and run FastAPI locally
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

### Deterministic Simulation CLI
```powershell
# Synthesize simulated data in dry-run mode (or --mode insert when DBs are running)
python -m simulator.generators.main --seed 42 --scale demo --mode dry-run
```

### Automated Tests & Frontend Checks
Use Python 3.13 to match the backend Docker image. Pytest reports the current
test count when it runs.

```powershell
# Backend tests for models, database, simulator, auth/RBAC and operational APIs
.venv\Scripts\python.exe -m pytest backend/tests -v

# Install the development tools once, then check both Python modules
.venv\Scripts\python.exe -m pip install black flake8
.venv\Scripts\python.exe -m flake8 backend simulator
.venv\Scripts\python.exe -m black --check backend simulator

# Frontend static checks & production build
cd frontend
npm run typecheck
npm run lint
npm run build
```

---

## 6. Contributing
All code changes must be submitted via pull request on a dedicated feature branch. See [CONTRIBUTING.md](CONTRIBUTING.md) for rules and branch naming conventions.
