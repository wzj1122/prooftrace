# ProofTrace Backend API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a tested FastAPI backend for ProofTrace that implements the approved API contract and the complete evidence-review workflow.

**Architecture:** A modular monolith organized by domain module under `app/`, using synchronous SQLAlchemy 2.0 for portable PostgreSQL/SQLite tests, Pydantic v2 for request/response schemas, FastAPI routers per domain, a local object-storage adapter for MVP uploads, a deterministic background review service, and an in-process WebSocket connection manager. Production uses PostgreSQL; tests use SQLite with the same models and services.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL, pypdf, ReportLab, PyJWT, uvicorn, pytest, httpx.

**Spec:** `spark-output/prd/prooftrace.md` and `artifacts/prooftrace/api_contract.yaml`.

## Global Constraints

- API paths and schemas must match `artifacts/prooftrace/api_contract.yaml` unless the implementation requires an additive endpoint.
- All resources are project-scoped and require bearer authentication.
- Every write endpoint must enforce project membership and role permissions on the server.
- Issues use optimistic locking through the `If-Match` header and return HTTP 409 on version conflict.
- AI-generated evidence starts unverified; AI cannot resolve issues.
- Uploaded files are private and served only through authenticated endpoints or short-lived download URLs.
- Tests must run against SQLite without external services.
- PostgreSQL is the production database; Alembic must provide an initial migration.
- No secrets are committed; configuration comes from environment variables.
- The backend must expose `/health` and OpenAPI docs at `/docs`.

---

### Task 1: Bootstrap backend, configuration, database, and test harness

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/.env.example`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/database.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_health.py`

**Interfaces:**
- Produces: `Settings`, `get_settings()`, `engine`, `SessionLocal`, `Base`, `get_db()`, `create_app()`.
- Produces: pytest fixtures `client`, `db_session`, `auth_headers`.

- [ ] **Step 1: Write the failing health test**

```python
from fastapi.testclient import TestClient
from app.main import create_app

def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Run the test and verify failure**

Run: `cd backend && pytest tests/test_health.py -v`
Expected: FAIL because `app.main` does not exist.

- [ ] **Step 3: Implement project bootstrap**

Create `pyproject.toml` with FastAPI, SQLAlchemy, Pydantic, pypdf, ReportLab, PyJWT, uvicorn, Alembic, pytest, and httpx dependencies. Implement settings with `DATABASE_URL`, `JWT_SECRET`, `STORAGE_DIR`, `CORS_ORIGINS`, and `ACCESS_TOKEN_EXPIRE_MINUTES`.

```python
# app/config.py
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./prooftrace.db"
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    storage_dir: str = "./storage"
    cors_origins: list[str] = ["http://localhost:3000"]

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

```python
# app/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import get_settings

class Base(DeclarativeBase):
    pass

settings = get_settings()
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

```python
# app/main.py
from fastapi import FastAPI
from .config import get_settings

def create_app() -> FastAPI:
    app = FastAPI(title="ProofTrace API", version="1.0.0")
    settings = get_settings()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app

app = create_app()
```

- [ ] **Step 4: Implement test fixtures**

`tests/conftest.py` must create a temporary SQLite database, call `Base.metadata.create_all`, override `get_db`, and provide a `client` fixture. Authentication fixtures may initially return empty headers and be extended in Task 2.

- [ ] **Step 5: Run tests**

Run: `cd backend && pytest -v`
Expected: PASS.

---

### Task 2: Authentication, users, projects, and membership

**Files:**
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/project.py`
- Create: `backend/app/schemas/auth.py`
- Create: `backend/app/schemas/project.py`
- Create: `backend/app/security.py`
- Create: `backend/app/dependencies.py`
- Create: `backend/app/routers/auth.py`
- Create: `backend/app/routers/projects.py`
- Create: `backend/tests/test_projects.py`

**Interfaces:**
- Consumes: `Base`, `get_db`, `Settings`.
- Produces: `User`, `Project`, `ProjectMember`, `ProjectRole`, `create_access_token()`, `get_current_user()`, `require_project_role()`.

- [ ] **Step 1: Write failing project tests**

```python
def test_create_and_list_project(client: TestClient, auth_headers: dict):
    response = client.post("/v1/projects", headers=auth_headers, json={
        "name": "Demo",
        "research_question": "Does evidence support the claim?",
    })
    assert response.status_code == 201
    project_id = response.json()["id"]

    response = client.get("/v1/projects", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == project_id
```

```python
def test_project_requires_authentication(client: TestClient):
    response = client.get("/v1/projects")
    assert response.status_code == 401
```

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend && pytest tests/test_projects.py -v`
Expected: FAIL because routers and models do not exist.

- [ ] **Step 3: Implement models and schemas**

`User` contains `id`, `email`, `name`, `created_at`. `Project` contains `id`, `name`, `research_question`, `description`, `status`, `created_by`, timestamps. `ProjectMember` contains `project_id`, `user_id`, and `role` with a unique constraint on the pair.

```python
# app/security.py
from datetime import datetime, timedelta, timezone
from jose import jwt
from .config import get_settings

def create_access_token(subject: str) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expire}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
```

- [ ] **Step 4: Implement demo authentication**

Add `POST /v1/auth/demo-login` accepting `email` and `name`. It upserts a demo user and returns `access_token`, `token_type`, and `user`. Production JWT verification remains in `get_current_user`.

- [ ] **Step 5: Implement project endpoints**

Implement `GET /v1/projects`, `POST /v1/projects`, `GET /v1/projects/{project_id}`, `DELETE /v1/projects/{project_id}`, and `POST /v1/projects/{project_id}/members`. Creating a project also creates an owner membership.

- [ ] **Step 6: Run tests**

Run: `cd backend && pytest tests/test_projects.py -v`
Expected: PASS.

---

### Task 3: Paper upload, private file storage, and PDF parsing

**Files:**
- Create: `backend/app/models/paper.py`
- Create: `backend/app/schemas/paper.py`
- Create: `backend/app/services/storage.py`
- Create: `backend/app/services/pdf_parser.py`
- Create: `backend/app/routers/papers.py`
- Create: `backend/tests/test_papers.py`

**Interfaces:**
- Consumes: `Project`, `require_project_role`.
- Produces: `Paper`, `TextBlock`, `LocalStorage`, `parse_pdf(path) -> list[PageExtraction]`.

- [ ] **Step 1: Write failing upload test**

```python
def test_upload_and_parse_pdf(client: TestClient, auth_headers: dict, project_id: str, pdf_bytes: bytes):
    response = client.post(f"/v1/projects/{project_id}/papers", headers=auth_headers, json={
        "file_name": "paper.pdf",
        "content_type": "application/pdf",
        "size_bytes": len(pdf_bytes),
    })
    assert response.status_code == 201
    upload_url = response.json()["upload"]["url"]

    response = client.put(upload_url, headers=auth_headers, content=pdf_bytes)
    assert response.status_code == 202

    response = client.post(upload_url.replace("/uploads/", "/uploads/") + "/complete", headers=auth_headers)
    assert response.status_code == 202
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_papers.py -v`
Expected: FAIL because paper endpoints do not exist.

- [ ] **Step 3: Implement storage and parser**

`LocalStorage.save(upload_id, data)` writes under `STORAGE_DIR/uploads`. `LocalStorage.path_for(paper)` resolves private files. `parse_pdf` uses pypdf to extract page count and page text, returning one text block per page with a default bounding box when coordinates are unavailable.

```python
@dataclass
class PageExtraction:
    page_number: int
    text: str
    bbox: dict[str, float]

def parse_pdf(path: Path) -> list[PageExtraction]:
    reader = PdfReader(str(path))
    return [
        PageExtraction(i + 1, page.extract_text() or "", {"x": 0, "y": 0, "width": 612, "height": 792})
        for i, page in enumerate(reader.pages)
    ]
```

- [ ] **Step 4: Implement upload endpoints**

Implement `POST /v1/projects/{project_id}/papers`, `PUT /v1/uploads/{upload_id}`, `POST /v1/uploads/{upload_id}/complete`, `GET /v1/papers/{paper_id}`, `DELETE /v1/papers/{paper_id}`, `POST /v1/papers/{paper_id}/reparse`, and `GET /v1/papers/{paper_id}/pages/{page_number}`.

- [ ] **Step 5: Enforce file boundaries**

Reject non-PDF content types, files over 50 MB, invalid PDF signatures, and uploads to projects where the user lacks editor permission. Return the contract error shape with a `trace_id`.

- [ ] **Step 6: Run tests**

Run: `cd backend && pytest tests/test_papers.py -v`
Expected: PASS.

---

### Task 4: Literature matrices and optimistic cell updates

**Files:**
- Create: `backend/app/models/matrix.py`
- Create: `backend/app/schemas/matrix.py`
- Create: `backend/app/routers/matrices.py`
- Create: `backend/tests/test_matrices.py`

**Interfaces:**
- Consumes: `Paper`, `Project`.
- Produces: `Matrix`, `MatrixCell`, `MatrixCellStatus`.

- [ ] **Step 1: Write failing matrix test**

```python
def test_create_matrix_and_update_cell(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    response = client.post(f"/v1/projects/{project_id}/matrices", headers=auth_headers, json={
        "name": "Literature matrix",
        "paper_ids": [paper_id],
    })
    assert response.status_code == 201
    matrix = response.json()
    cell = matrix["cells"][0]

    response = client.patch(
        f"/v1/matrices/{matrix['id']}/cells/{cell['id']}",
        headers={**auth_headers, "If-Match": str(cell["version"])},
        json={"value": "Updated", "status": "draft"},
    )
    assert response.status_code == 200
    assert response.json()["value"] == "Updated"
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_matrices.py -v`
Expected: FAIL because matrix endpoints do not exist.

- [ ] **Step 3: Implement matrix creation**

Default rows are `research_question`, `sample`, `method`, `finding`, and `limitation`. Creating a matrix generates one cell per row and paper with `status="empty"`.

- [ ] **Step 4: Implement optimistic updates**

Read `If-Match`, compare with `MatrixCell.version`, increment on success, and return HTTP 409 with code `VERSION_CONFLICT` on mismatch.

- [ ] **Step 5: Run tests**

Run: `cd backend && pytest tests/test_matrices.py -v`
Expected: PASS.

---

### Task 5: Claims, evidence, and anchor validation

**Files:**
- Create: `backend/app/models/evidence.py`
- Create: `backend/app/schemas/evidence.py`
- Create: `backend/app/routers/evidence.py`
- Create: `backend/app/routers/claims.py`
- Create: `backend/tests/test_evidence.py`

**Interfaces:**
- Consumes: `Paper`, `TextBlock`, `Project`.
- Produces: `Claim`, `Evidence`, `EvidenceRelation`, `Sufficiency`.

- [ ] **Step 1: Write failing evidence test**

```python
def test_create_grounded_evidence(client: TestClient, auth_headers: dict, claim_id: str, paper_id: str):
    response = client.post(f"/v1/claims/{claim_id}/evidence", headers=auth_headers, json={
        "paper_id": paper_id,
        "claim_id": claim_id,
        "relation": "supports",
        "quote": "The result was positive.",
        "page_number": 2,
        "extraction_version": 1,
        "confidence": "medium",
    })
    assert response.status_code == 201
    assert response.json()["verified"] is False
    assert response.json()["anchor_status"] == "valid"
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_evidence.py -v`
Expected: FAIL because evidence endpoints do not exist.

- [ ] **Step 3: Implement claims and evidence**

Add `POST /v1/projects/{project_id}/claims` and `GET /v1/projects/{project_id}/claims` as additive endpoints required by the review workflow. Evidence creation validates that the paper belongs to the claim project and that the page exists.

- [ ] **Step 4: Implement verification and stale anchors**

Only human users may set `verified=true`. Reparsing a paper increments `parse_version` and marks existing evidence `needs_recheck`.

- [ ] **Step 5: Run tests**

Run: `cd backend && pytest tests/test_evidence.py -v`
Expected: PASS.

---

### Task 6: Review sessions, issue state machine, comments, and deterministic review

**Files:**
- Create: `backend/app/models/review.py`
- Create: `backend/app/schemas/review.py`
- Create: `backend/app/services/review_service.py`
- Create: `backend/app/routers/reviews.py`
- Create: `backend/tests/test_reviews.py`

**Interfaces:**
- Consumes: `Claim`, `Evidence`, `Project`, `realtime.broadcast`.
- Produces: `ReviewSession`, `ReviewIssue`, `Comment`, `run_deterministic_review(session_id, db)`.

- [ ] **Step 1: Write failing review test**

```python
def test_create_issue_and_resolve(client: TestClient, auth_headers: dict, session_id: str, user_id: str):
    response = client.post(f"/v1/review-sessions/{session_id}/issues", headers=auth_headers, json={
        "title": "Claim is overstated",
        "description": "Evidence is mixed.",
        "issue_type": "overstated_claim",
        "severity": "blocker",
        "resolution_criteria": "The claim is qualified.",
        "source": "human",
    })
    assert response.status_code == 201
    issue = response.json()

    response = client.post(
        f"/v1/issues/{issue['id']}/resolve",
        headers={**auth_headers, "If-Match": str(issue["version"])},
        json={"resolution_summary": "Qualified in the revised draft."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_reviews.py -v`
Expected: FAIL because review endpoints do not exist.

- [ ] **Step 3: Implement review sessions**

`POST /v1/projects/{project_id}/review-sessions` validates papers and queues deterministic review through FastAPI `BackgroundTasks`.

- [ ] **Step 4: Implement deterministic review rules**

For each claim in the project: create a `conflicting_evidence` issue when both supports and contradicts evidence exist; create an `insufficient_evidence` issue when no evidence exists; create an `overstated_claim` issue when supports evidence is qualified by at least one qualifies record. Every generated issue includes evidence IDs, suggested action, and resolution criteria.

- [ ] **Step 5: Implement issue state machine**

Allowed transitions: `open→triage→assigned→evidence_added→pending_recheck→resolved`; any active state may transition to `dismissed` with a reason. `resolved` requires `resolution_summary`; `assigned` requires an assignee. AI-created issues cannot be auto-resolved.

- [ ] **Step 6: Implement comments and evidence attachment**

Add `GET/POST /v1/issues/{issue_id}/comments` and `POST /v1/issues/{issue_id}/evidence`.

- [ ] **Step 7: Run tests**

Run: `cd backend && pytest tests/test_reviews.py -v`
Expected: PASS.

---

### Task 7: Task board synchronization

**Files:**
- Create: `backend/app/models/task.py`
- Create: `backend/app/schemas/task.py`
- Create: `backend/app/services/task_service.py`
- Create: `backend/app/routers/tasks.py`
- Create: `backend/tests/test_tasks.py`

**Interfaces:**
- Consumes: `ReviewIssue`.
- Produces: `Task`, `sync_task_from_issue(issue, db)`.

- [ ] **Step 1: Write failing task test**

```python
def test_issue_creates_task_and_status_syncs(client: TestClient, auth_headers: dict, project_id: str, issue_id: str):
    response = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers)
    assert response.status_code == 200
    task = next(item for item in response.json()["items"] if item["issue_id"] == issue_id)

    response = client.patch(
        f"/v1/tasks/{task['id']}",
        headers={**auth_headers, "If-Match": str(task["version"])},
        json={"status": "in_review"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "in_review"
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_tasks.py -v`
Expected: FAIL because task endpoints do not exist.

- [ ] **Step 3: Implement one-to-one task creation**

Every issue creates a task. Mapping: `open/triage→todo`, `assigned/evidence_added→in_progress`, `pending_recheck→in_review`, `resolved/dismissed→done`.

- [ ] **Step 4: Implement bidirectional synchronization**

Task updates propagate to issue status; issue updates propagate to task status. Use version checks and broadcast realtime events.

- [ ] **Step 5: Run tests**

Run: `cd backend && pytest tests/test_tasks.py -v`
Expected: PASS.

---

### Task 8: Report generation and export

**Files:**
- Create: `backend/app/models/report.py`
- Create: `backend/app/schemas/report.py`
- Create: `backend/app/services/report_service.py`
- Create: `backend/app/routers/reports.py`
- Create: `backend/tests/test_reports.py`

**Interfaces:**
- Consumes: `Project`, `ReviewIssue`, `Evidence`.
- Produces: `Report`, `generate_report(report_id, db)`.

- [ ] **Step 1: Write failing report test**

```python
def test_export_markdown_report(client: TestClient, auth_headers: dict, project_id: str):
    response = client.post(f"/v1/projects/{project_id}/reports", headers=auth_headers, json={"format": "markdown"})
    assert response.status_code == 202
    report_id = response.json()["id"]

    response = client.get(f"/v1/reports/{report_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] in {"ready", "generating"}

    response = client.get(f"/v1/reports/{report_id}/download", headers=auth_headers)
    assert response.status_code == 200
    assert "url" in response.json()
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_reports.py -v`
Expected: FAIL because report endpoints do not exist.

- [ ] **Step 3: Implement report service**

Generate Markdown, CSV, PDF, and graph PNG. PDF uses ReportLab with a CJK-capable font when available and falls back to English labels if no CJK font is configured. Reports include project summary, paper list, issue statistics, evidence excerpts, resolution history, and unresolved risks.

- [ ] **Step 4: Implement export endpoints**

Implement `POST /v1/projects/{project_id}/reports`, `GET /v1/reports/{report_id}`, and `GET /v1/reports/{report_id}/download`. Downloads are authenticated and return a short-lived local URL.

- [ ] **Step 5: Run tests**

Run: `cd backend && pytest tests/test_reports.py -v`
Expected: PASS.

---

### Task 9: WebSocket realtime collaboration

**Files:**
- Create: `backend/app/services/realtime.py`
- Create: `backend/app/routers/ws.py`
- Create: `backend/tests/test_ws.py`
- Modify: `backend/app/routers/reviews.py`
- Modify: `backend/app/routers/tasks.py`

**Interfaces:**
- Consumes: JWT authentication, `ReviewSession`.
- Produces: `ConnectionManager`, `broadcast(session_id, event)`, `WebSocket /v1/ws/review/{session_id}`.

- [ ] **Step 1: Write failing WebSocket test**

```python
def test_websocket_presence(client: TestClient, auth_headers: dict, session_id: str):
    token = auth_headers["Authorization"].removeprefix("Bearer ")
    with client.websocket_connect(f"/v1/ws/review/{session_id}?token={token}") as websocket:
        event = websocket.receive_json()
        assert event["type"] == "presence.joined"
        assert event["session_id"] == session_id
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_ws.py -v`
Expected: FAIL because WebSocket route does not exist.

- [ ] **Step 3: Implement connection manager**

Maintain a dictionary of `session_id -> set[WebSocket]`. Provide async `connect`, `disconnect`, and `broadcast` methods with JSON serialization and per-connection error handling.

- [ ] **Step 4: Implement authenticated WebSocket route**

Validate the bearer token from the `token` query parameter, verify project membership, send `presence.joined`, and send `presence.left` to remaining members on disconnect.

- [ ] **Step 5: Broadcast domain events**

Broadcast `issue.created`, `issue.updated`, `issue.comment_added`, `evidence.added`, and `task.updated` after successful commits.

- [ ] **Step 6: Run tests**

Run: `cd backend && pytest tests/test_ws.py -v`
Expected: PASS.

---

### Task 10: Alembic migration, seed command, integration tests, and verification

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/0001_initial.py`
- Create: `backend/app/seed.py`
- Create: `backend/tests/test_integration.py`
- Create: `backend/Dockerfile`
- Create: `backend/docker-compose.yml`

**Interfaces:**
- Consumes: All models and routers.
- Produces: `alembic upgrade head`, `python -m app.seed`, `docker compose up --build`.

- [ ] **Step 1: Write failing end-to-end test**

```python
def test_complete_review_workflow(client: TestClient, auth_headers: dict):
    project = client.post("/v1/projects", headers=auth_headers, json={
        "name": "Integration", "research_question": "Is the claim supported?"
    }).json()
    claim = client.post(f"/v1/projects/{project['id']}/claims", headers=auth_headers, json={
        "text": "The intervention works.", "claim_type": "review_claim"
    }).json()
    session = client.post(f"/v1/projects/{project['id']}/review-sessions", headers=auth_headers, json={
        "mode": "single_paper", "paper_ids": [], "claim_ids": [claim["id"]]
    }).json()
    issues = client.get(f"/v1/review-sessions/{session['id']}/issues", headers=auth_headers).json()["items"]
    assert any(issue["issue_type"] == "insufficient_evidence" for issue in issues)
```

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && pytest tests/test_integration.py -v`
Expected: FAIL until all modules are wired into `create_app`.

- [ ] **Step 3: Wire routers and CORS**

Register all routers under `/v1`, add CORS middleware from settings, and ensure `/health` remains public.

- [ ] **Step 4: Create Alembic migration**

Generate an initial migration containing all tables, foreign keys, unique constraints, and indexes. Test `alembic upgrade head` against a temporary PostgreSQL or SQLite URL.

- [ ] **Step 5: Create demo seed command**

Load `artifacts/prooftrace/demo_data.json`, map synthetic string IDs to UUIDs, create users, project, papers without files, matrix, claims, evidence, review session, issues, comments, and tasks.

- [ ] **Step 6: Add Docker runtime**

`Dockerfile` installs the package and runs `uvicorn app.main:app --host 0.0.0.0 --port 8000`. `docker-compose.yml` defines the API and PostgreSQL with a named volume.

- [ ] **Step 7: Run full verification**

Run: `cd backend && pytest -v && alembic upgrade head && python -m compileall app`
Expected: all tests pass, migration applies, and compilation succeeds.

---

## Self-Review

### Spec coverage

- Projects and membership: Task 2.
- Paper upload, storage, parsing, and anchors: Task 3.
- Literature matrix: Task 4.
- Claims and evidence: Task 5.
- Single and cross-paper review: Task 6.
- Issue lifecycle and comments: Task 6.
- Task board synchronization: Task 7.
- Report export: Task 8.
- Realtime collaboration: Task 9.
- Production migration and demo seed: Task 10.

### Deliberate MVP simplifications

- Local filesystem replaces S3-compatible object storage but preserves private file access.
- FastAPI `BackgroundTasks` replaces a distributed queue while keeping asynchronous job status in the database.
- Deterministic review rules replace an external LLM call but preserve structured output and human confirmation.
- In-process WebSocket presence replaces Redis pub/sub and is sufficient for a single-instance competition deployment.

### Placeholder scan

No task may use “TBD”, “implement later”, or unspecified error handling. Each task includes a failing test, a concrete implementation target, and a verification command.
