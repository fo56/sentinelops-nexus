# SentinelOps Nexus: Codebase Knowledge

| | |
|---|---|
| Commit | `2d86f14788f25100463cc97e92e09f65f7acd997` (merge of pull request 1, the fix-up) |
| Branch | `claude/project-thread-tgex6s`, identical to `main` at this commit |
| Working tree | Clean when analysed. The same pull request adds this folder and corrects `README.md` and `backend/.env.example`; application code is unchanged |
| Date | 2026-12-26 |
| Checks run | Python syntax: 34 of 34 files parse. JSX syntax: 46 of 46 files parse. Undefined-variable check: 1 error (`frontend/src/pages/FacilityOps.jsx:291`). Build, repo lint and the RAG scripts were not run, see [section 13](#13-build-run-and-test). |

Paths are relative to the repo root. *(inferred: ...)* marks a conclusion drawn from reading that was not confirmed by running the app.

## TL;DR

SentinelOps Nexus is a React and FastAPI app where admins assign missions to agents and repairs to technicians, plus a document search and chat feature that uses a local Ollama model. Data lives in MongoDB, document embeddings in ChromaDB on disk. **Before changing code, know that API responses built from aliased Pydantic models return `_id`, not `id`, and every page must map it.** `FacilityOps.jsx` does not, so assigning, viewing and deleting facility issues from that page is broken. There is no CI, no automated test suite and no lockfile or version pinning on most backend packages, so nothing will catch a regression for you.

## 1. What this system is

A small internal operations tool with a spy or "ranger" theme. There are three roles:

- **Admin**: creates users, missions and knowledge documents; assigns work.
- **Agent**: carries out missions, reports facility issues, reads "agent" documents.
- **Technician**: fixes facility issues, reads "technician" documents.

Agents and technicians earn points: +50 for success, -25 for failure. It is one backend process and one single-page frontend. No deployment config exists in the repo.

## 2. Features

| Feature | Business purpose | Entry point | Main modules | Depends on |
|---|---|---|---|---|
| Password login | Get a JWT | `POST /auth/login` (`backend/app/identity_vault/auth_routes.py:43`) | `UserService`, `backend/app/utils/auth.py` | MongoDB |
| Token login | Log in with a 30-day token an admin hands out | `POST /auth/token-login` (`backend/app/identity_vault/auth_routes.py:125`) | `UserService.validate_token` | MongoDB |
| User management | Create, suspend, activate, delete users | `/admin/users`, `/admin/create-user` (`backend/app/identity_vault/admin_routes.py:25`) | `UserService` | MongoDB |
| Identity logs | Login audit (API only, no page) | `GET /admin/identity-logs` (`backend/app/identity_vault/admin_routes.py:224`) | `UserService` | MongoDB |
| Mission board | Create, assign, finish missions | `/api/ops-planner/*` (`backend/app/ops_planner/routes.py:29`) | `MissionService` | MongoDB |
| Live mission updates | Refresh boards without polling | `WS /api/ops-planner/ws` (`backend/app/ops_planner/routes.py:543`) | `ConnectionManager` | Process memory |
| Mission documents | Attach evidence (API only, no page, no download route) | `POST /api/ops-planner/missions/{id}/documents` (`backend/app/ops_planner/routes.py:360`) | `MissionService` | Local disk |
| Facility issues | Report and assign repairs | `/facility-ops/*` (`backend/app/facility_ops/routes.py:18`) | `FacilityOpsService` | MongoDB |
| "AI suggestions" on issues | Hints for technicians. Fixed rules, no model involved | Created with the issue (`backend/app/facility_ops/services.py:69`) | `FacilityOpsService` | None |
| Knowledge Crystal | Upload, list, search documents | `/kb/*` (`backend/app/knowledge_crystal/routes.py:21`) | `KBPageService`, `KBSearchService` | MongoDB, ChromaDB, Ollama |
| Chat with AI | Answer questions from documents | `POST /kb/chat` (`backend/app/knowledge_crystal/routes.py:237`) | `KBChatService` | ChromaDB, Ollama |
| Dashboards | Counts and scores | `/api/ops-planner/dashboard-stats`, `/api/ops-planner/ranger-stats` (`backend/app/ops_planner/routes.py:677`, `backend/app/ops_planner/routes.py:730`) | Inline queries in routes | MongoDB |

## 3. Tech stack

- **Backend** (about 7,200 lines of Python in 34 files, tests included): FastAPI, Pydantic v2 with `pydantic-settings`, Motor (async MongoDB), `python-jose` for JWT, `passlib` with `bcrypt==4.0.1`, ChromaDB, `requests` and `httpx` for Ollama. Most packages are unpinned (`backend/requirements.txt:1`).
- **Frontend** (about 6,800 lines of JS and JSX in 46 files): React 19, React Router 7, Vite 7, `lucide-react` icons, plain CSS and inline styles (`frontend/package.json:13`). JavaScript only, no TypeScript.
- **Storage**: MongoDB for records, ChromaDB in `./vector_db`, uploaded files in `uploads/missions`.
- **Models**: Ollama with `llama3.2:1b` for text and `nomic-embed-text` for embeddings (`backend/app/config/settings.py:34`).
- **Declared but never imported**: `langchain`, `langchain-core`, `qrcode`, `pyotp`, `openpyxl`, `pandas`, `aiofiles`, `Pillow` in the backend; `axios` in the frontend.
- **Generated code**: none.

## 4. Architecture

```mermaid
flowchart LR
  SPA["React SPA<br/>frontend/src"]
  API["FastAPI app<br/>backend/app/main.py"]
  AUTH["identity_vault<br/>/auth and /admin"]
  OPS["ops_planner<br/>/api/ops-planner"]
  WS["ConnectionManager<br/>in-process WebSocket rooms"]
  FAC["facility_ops<br/>/facility-ops"]
  KB["knowledge_crystal<br/>/kb"]
  DEPS["utils/dependencies.py<br/>JWT, then user lookup"]
  MONGO[("MongoDB")]
  CHROMA[("ChromaDB<br/>./vector_db")]
  OLLAMA["Ollama HTTP API"]
  DISK[("uploads/missions")]
  SPA -->|"REST and SSE"| API
  SPA <-->|"WebSocket, JWT in query"| WS
  API --> AUTH
  API --> OPS
  API --> FAC
  API --> KB
  AUTH --> DEPS
  OPS --> DEPS
  FAC --> DEPS
  KB --> DEPS
  DEPS --> MONGO
  AUTH --> MONGO
  OPS --> MONGO
  OPS --> WS
  OPS --> DISK
  FAC --> MONGO
  KB --> MONGO
  KB --> CHROMA
  KB --> OLLAMA
```

Source: [assets/architecture.mmd](assets/architecture.mmd)

Each backend feature is a package with the same layout: `routes.py` (HTTP and permissions), `services.py` (logic and database access) and `models.py` (Pydantic). `backend/app/main.py:55` mounts the five routers. There is no repository layer, event bus or background worker. The indirect wiring to know about is:

- **FastAPI dependencies** inject the database and the current user (`backend/app/utils/dependencies.py:19`).
- **Module-level singletons**: `settings`, the MongoDB `db`, the embedding service, the vector store and the WebSocket `manager` (`backend/app/ops_planner/websocket.py:206`).
- **Startup hook**: connects to MongoDB, then sets up Ollama and ChromaDB (`backend/app/main.py:31`). A MongoDB failure stops the app (`backend/app/database/mongodb.py:39`). An Ollama failure only prints a warning, followed by "Knowledge Crystal is ready!" regardless (`backend/app/main.py:44`).

## 5. Repository map

| Path | What it is for |
|---|---|
| `backend/app/main.py` | App creation, CORS, startup, router mounting |
| `backend/app/config/settings.py` | All settings, read from `backend/.env` |
| `backend/app/database/mongodb.py` | Connection and indexes |
| `backend/app/utils/` | JWT helpers and the login and role dependencies |
| `backend/app/identity_vault/` | Login, users, identity logs, `init_admin` script |
| `backend/app/ops_planner/` | Missions, scoring, WebSocket, dashboard statistics |
| `backend/app/facility_ops/` | Facility issues |
| `backend/app/knowledge_crystal/` | Documents, embeddings, search, chat |
| `backend/create_admin.py` | Creates or **replaces** the admin account |
| `backend/tests/knowledge_crystal/` | Manual scripts, not automated tests |
| `frontend/src/router/routes.jsx` | Every page route |
| `frontend/src/context/AuthContext.jsx` | Login state |
| `frontend/src/services/` | API clients |
| `frontend/src/hooks/useWebSocket.js` | Live updates with reconnect |
| `frontend/src/pages/` | One file per page |
| `frontend/src/components/ui/` | Shared Card, Button, Input, Modal |
| `frontend/src/components/OpsPlanner/`, `frontend/src/components/FacilityOps/` | Modals and cards for those pages |

## 6. Entry points

### HTTP and WebSocket routes

"Any" means any active logged-in user.

| Route | Access | Defined at |
|---|---|---|
| `GET /`, `GET /health` | Public | `backend/app/main.py:63`, `backend/app/main.py:71` |
| `POST /auth/login`, `POST /auth/token-login` | Public | `backend/app/identity_vault/auth_routes.py:43`, `backend/app/identity_vault/auth_routes.py:125` |
| `GET /auth/validate?token=` | Public, checks the token it is given | `backend/app/identity_vault/auth_routes.py:193` |
| `GET /auth/me` | Any | `backend/app/identity_vault/auth_routes.py:236` |
| `POST /admin/create-user` | Admin | `backend/app/identity_vault/admin_routes.py:25` |
| `GET /admin/users`, `GET /admin/users/{id}` | Admin | `backend/app/identity_vault/admin_routes.py:125`, `backend/app/identity_vault/admin_routes.py:186` |
| `GET /admin/identity-logs` | Admin | `backend/app/identity_vault/admin_routes.py:224` |
| `PUT /admin/users/{id}`, `/suspend`, `/activate` | Admin | `backend/app/identity_vault/admin_routes.py:271`, `backend/app/identity_vault/admin_routes.py:330`, `backend/app/identity_vault/admin_routes.py:375` |
| `DELETE /admin/users/{id}` | Admin | `backend/app/identity_vault/admin_routes.py:420` |
| `POST /kb/create`, `POST /kb/upload-document` | Admin | `backend/app/knowledge_crystal/routes.py:24`, `backend/app/knowledge_crystal/routes.py:258` |
| `GET /kb/page/{id}` | Any, own category only | `backend/app/knowledge_crystal/routes.py:49` |
| `PUT /kb/page/{id}`, `DELETE /kb/page/{id}` | Admin | `backend/app/knowledge_crystal/routes.py:137`, `backend/app/knowledge_crystal/routes.py:157` |
| `GET /kb/pages`, `GET /kb/search`, `POST /kb/chat` | Any, own category only | `backend/app/knowledge_crystal/routes.py:69`, `backend/app/knowledge_crystal/routes.py:173`, `backend/app/knowledge_crystal/routes.py:237` |
| `GET /kb/stats` | Admin | `backend/app/knowledge_crystal/routes.py:301` |
| `GET /kb/health`, `GET /api/ops-planner/health` | Public | `backend/app/knowledge_crystal/routes.py:340`, `backend/app/ops_planner/routes.py:457` |
| `POST /api/ops-planner/missions` | Admin | `backend/app/ops_planner/routes.py:36` |
| `GET /api/ops-planner/missions`, `/missions/{id}`, `/missions/{id}/activity`, `/board` | Any | `backend/app/ops_planner/routes.py:61`, `backend/app/ops_planner/routes.py:95`, `backend/app/ops_planner/routes.py:427`, `backend/app/ops_planner/routes.py:231` |
| `PATCH` or `DELETE /api/ops-planner/missions/{id}` | Admin. Delete marks it aborted | `backend/app/ops_planner/routes.py:120`, `backend/app/ops_planner/routes.py:140` |
| `POST /api/ops-planner/missions/{id}/assign` | Admin | `backend/app/ops_planner/routes.py:163` |
| `PATCH /api/ops-planner/missions/{id}/status` | Admin or the assigned agent | `backend/app/ops_planner/routes.py:191` |
| `GET /api/ops-planner/agents/available` | Admin | `backend/app/ops_planner/routes.py:262` |
| `GET /api/ops-planner/agents/{id}/work` | Admin or that agent | `backend/app/ops_planner/routes.py:286` |
| `GET /api/ops-planner/my-work` | Agent | `backend/app/ops_planner/routes.py:325` |
| `POST` or `GET /api/ops-planner/missions/{id}/documents` | Admin or the assigned agent | `backend/app/ops_planner/routes.py:360`, `backend/app/ops_planner/routes.py:393` |
| `GET /api/ops-planner/stats`, `/ws/info`, `/dashboard-stats` | Admin | `backend/app/ops_planner/routes.py:479`, `backend/app/ops_planner/routes.py:659`, `backend/app/ops_planner/routes.py:677` |
| `GET /api/ops-planner/ranger-stats` | Any | `backend/app/ops_planner/routes.py:730` |
| `WS /api/ops-planner/ws?token=` | Valid JWT only | `backend/app/ops_planner/routes.py:543` |
| `POST /facility-ops/issues` | Admin, agent | `backend/app/facility_ops/routes.py:26` |
| `GET /facility-ops/issues`, `/issues/solved`, `/issues/{id}` | Any; technicians see only their own | `backend/app/facility_ops/routes.py:59`, `backend/app/facility_ops/routes.py:90`, `backend/app/facility_ops/routes.py:116` |
| `POST /facility-ops/issues/{id}/assign` | Admin | `backend/app/facility_ops/routes.py:146` |
| `POST /facility-ops/issues/{id}/outcome` | The assigned technician | `backend/app/facility_ops/routes.py:185` |
| `PATCH /facility-ops/issues/{id}/status`, `DELETE /facility-ops/issues/{id}` | Admin | `backend/app/facility_ops/routes.py:226`, `backend/app/facility_ops/routes.py:263` |
| `GET /facility-ops/technicians` | Admin | `backend/app/facility_ops/routes.py:303` |
| `GET /facility-ops/stats` | Admin, agent | `backend/app/facility_ops/routes.py:335` |

### Pages

All in `frontend/src/router/routes.jsx:20`. `/login` is public. `/admin/dashboard`, `/admin/overview`, `/admin/users`, `/admin/create-ranger`, `/admin/ops-planner` and `/admin/facility-ops` need the admin role. `/agent/dashboard` needs agent and `/technician/dashboard` needs technician. `/ranger/dashboard`, `/knowledge`, `/facility-ops`, `/ops-planner`, `/ranger/ops-planner` and `/ranger/facility-ops` accept any logged-in user. Anything else goes to `/login`.

### Scripts

- `python create_admin.py` from `backend/`: deletes any user with the default admin email, then inserts a new admin (`backend/create_admin.py:24`).
- `python -m app.identity_vault.init_admin` from `backend/`: creates an admin only when none exists (`backend/app/identity_vault/init_admin.py:29`).

There are no scheduled jobs, queue workers or migrations.

## 7. Key flows

### 7.1 Mission lifecycle (the main flow)

```mermaid
sequenceDiagram
  participant Admin as Admin browser
  participant Agent as Agent browser
  participant API as ops_planner/routes.py
  participant SVC as MissionService
  participant DB as MongoDB
  participant WS as ConnectionManager
  Admin->>API: POST /missions
  API->>SVC: create_mission
  SVC->>DB: insert mission (pending)
  SVC->>WS: broadcast mission_created to everyone
  Admin->>API: POST /missions/{id}/assign
  API->>SVC: assign_mission_to_agent
  SVC->>DB: mission in_progress, agent busy
  SVC->>WS: mission_assigned to room and to the agent
  WS-->>Agent: mission_assigned
  Agent->>API: GET /my-work (refetch)
  Agent->>API: PATCH /missions/{id}/status
  API->>SVC: update_mission_status
  SVC->>DB: conditional update on old status and agent
  alt no document matched
    SVC-->>Agent: 409 Conflict
  else matched
    SVC->>DB: score +50 or -25, agent free
    SVC->>WS: mission_moved to room
  end
```

Source: [assets/mission-flow.mmd](assets/mission-flow.mmd)

1. The admin submits the form; the page posts it (`frontend/src/pages/OpsPlanner.jsx:115`). `MissionCreate` validates the fields (`backend/app/ops_planner/models.py:44`).
2. `create_mission` inserts a `pending` mission, logs it, and broadcasts to **every** connected client (`backend/app/ops_planner/services.py:49`).
3. The admin picks from free, active agents (`backend/app/ops_planner/services.py:579`), then assigns.
4. `assign_mission_to_agent` rejects closed or already assigned missions, the agent who last failed this mission, non-agents, and agents who are not `free` (`backend/app/ops_planner/services.py:310`). It then writes the mission and the agent as two separate updates (`backend/app/ops_planner/services.py:362`, `backend/app/ops_planner/services.py:374`).
5. The room gets `mission_assigned`, and the agent is messaged directly because they have not joined that room yet (`backend/app/ops_planner/services.py:397`).
6. The agent's page sees the event and refetches everything (`frontend/src/pages/OpsPlanner.jsx:43`).
7. The agent submits a result. `update_mission_status` checks ownership and that the mission is not closed (`backend/app/ops_planner/services.py:436`, `backend/app/ops_planner/services.py:443`).
8. The update only matches if status and agent are unchanged since they were read. Otherwise the caller gets 409 (`backend/app/ops_planner/services.py:472`). This stops double scoring.
9. After a successful update the score changes and the agent is freed (`backend/app/ops_planner/services.py:487`). These are separate writes, so a crash in between leaves the agent `busy`.

```mermaid
stateDiagram-v2
  [*] --> pending: create
  pending --> in_progress: assign
  in_progress --> completed: complete, +50
  in_progress --> pending: fail, -25, same agent barred
  in_progress --> pending: set pending, no score change
  pending --> aborted: abort
  in_progress --> aborted: abort
  completed --> aborted: DELETE
```

Source: [assets/mission-states.mmd](assets/mission-states.mmd). `failed` is an accepted input but is never stored through this API: a failed mission goes back to `pending` (`backend/app/ops_planner/services.py:462`). The diagram shows the normal paths. The status route also accepts `in_progress` or `completed` on an unassigned mission from an admin, because it has no table of allowed transitions.

### 7.2 Login and authenticated requests

1. `AuthContext.login` calls `POST /auth/login` (`frontend/src/context/AuthContext.jsx:43`) and the service stores the JWT, role, email and id in `localStorage` (`frontend/src/services/api.js:91`).
2. `authenticate_user` checks the bcrypt hash and that the account is active (`backend/app/identity_vault/services.py:143`). Failures give the same 401 and are recorded in `identity_logs` (`backend/app/identity_vault/auth_routes.py:64`).
3. The JWT carries `sub` (email), `role` and `user_id`, valid for `ACCESS_TOKEN_EXPIRE_MINUTES` (`backend/app/identity_vault/auth_routes.py:95`). Token login issues a 60-minute JWT with `sub` only (`backend/app/identity_vault/auth_routes.py:166`).
4. On each request `get_current_user` decodes the JWT, loads the user by email, and rejects accounts that are not active (`backend/app/utils/dependencies.py:35`). **The role comes from the database, not the JWT**, so role changes and suspensions apply at once on REST routes.
5. On page load the frontend calls `/auth/me`; any error, even a network error, clears `localStorage` and logs the user out (`frontend/src/context/AuthContext.jsx:33`).

### 7.3 Document upload, search and chat

**Upload**

1. The browser reads the file as text (`frontend/src/components/UploadDocumentModal.jsx:35`) and posts JSON to `/kb/create`, not `/kb/upload-document` (`frontend/src/services/knowledgeCrystalService.js:25`).
2. `create_page` builds a header with title, category and country, splits the text into chunks of about 250 words with 50 words of overlap, and prefixes the header to each (`backend/app/knowledge_crystal/services.py:39`, `backend/app/knowledge_crystal/embedding_service.py:35`).
3. Each chunk is embedded with one Ollama call (`backend/app/knowledge_crystal/embedding_service.py:107`). Ollama then writes a summary; on failure the first 500 characters are used (`backend/app/knowledge_crystal/services.py:252`).
4. The page goes to MongoDB as `indexing`, chunks go to ChromaDB, then the status becomes `indexed` or `error` (`backend/app/knowledge_crystal/services.py:78`).

**Search and chat**

1. The route sets the category from the user's database role; a role sent by the client is overwritten (`backend/app/knowledge_crystal/routes.py:201`, `backend/app/knowledge_crystal/routes.py:247`).
2. `search` embeds the query, filters by category inside ChromaDB, then loads each page from MongoDB and keeps one chunk per page (`backend/app/knowledge_crystal/services.py:319`, `backend/app/knowledge_crystal/services.py:339`).
3. Chat stops with a "No relevant documents" message if the best match scores under 0.5 (`backend/app/knowledge_crystal/services.py:547`).
4. Otherwise it sends server-sent events: one `sources`, many `content`, optional `error`, then `done` (`backend/app/knowledge_crystal/services.py:554`). The browser parses these by hand (`frontend/src/services/knowledgeCrystalService.js:139`).

### 7.4 Facility issue lifecycle

1. An admin or agent creates an issue; it gets the next number from the `counters` collection and rule-based suggestions (`backend/app/facility_ops/services.py:26`, `backend/app/facility_ops/services.py:118`).
2. An admin assigns an active technician, which sets `in_progress` (`backend/app/facility_ops/services.py:226`). Technicians have no free or busy state and can hold many issues.
3. The technician submits `success` or `failed` with notes of at least 10 characters (`backend/app/facility_ops/models.py:76`).
4. A conditional update prevents double submission, then the score changes (`backend/app/facility_ops/services.py:320`). Success sets `completed`; failure returns the issue to `pending` with no technician. Unlike missions, the same technician can be assigned again.

## 8. How features interact

- **`users` is shared by everything.** Missions write `score`, `availability` and the mission counters (`backend/app/ops_planner/services.py:832`); facility ops writes `score` (`backend/app/facility_ops/services.py:62`). Both are plain MongoDB updates that bypass `UserService`.
- **Ranger statistics read across features**: `ranger-stats` counts both missions and issues (`backend/app/ops_planner/routes.py:758`).
- **Links between records are strings, not ObjectIds.** Convert with `str(user["_id"])` before comparing, and `ObjectId(...)` when querying `_id`.
- **Deleting a user does not clean up** (`backend/app/identity_vault/admin_routes.py:420`). Their missions and issues keep pointing at them.
- **Suspending a user does not release their work.** An active mission stays `in_progress`.
- **Knowledge documents and missions are not connected.** `mission_id` on a document is free text; files attached to a mission are not indexed for search.
- **The chat button appears on every dashboard page** through `DashboardLayout` (`frontend/src/components/DashboardLayout.jsx:308`).

## 9. Cross-cutting concerns

- **Authentication**: `get_current_user` and `get_current_admin` in `backend/app/utils/dependencies.py:19` and `backend/app/utils/dependencies.py:72`. There is no global middleware, so a route without one of these dependencies is public.
- **Permissions**: identity, ops and knowledge routes use dependencies; facility ops checks `role` inside each handler (`backend/app/facility_ops/routes.py:44`). Stored `permissions` are returned by `/auth/me` but nothing enforces them.
- **Routes without login**: `/`, `/health`, `/kb/health`, `/api/ops-planner/health`, the two login routes, `/auth/validate`, and FastAPI's default `/docs`, `/redoc` and `/openapi.json`.
- **Frontend guards**: `ProtectedRoute` hides pages by role (`frontend/src/components/ProtectedRoute.jsx:22`). This is convenience only; the backend is the real check.
- **Validation**: Pydantic on request bodies, except `PUT /admin/users/{id}`, which takes a raw dict and checks one field (`backend/app/identity_vault/admin_routes.py:271`).
- **Errors**: ops services raise `HTTPException`; facility services raise `ValueError` or `PermissionError`, which routes translate. Knowledge services return `{"success": False}`. Many handlers put the exception text in the 500 response.
- **Transactions**: none. Status changes are guarded by conditional updates; assignments are not.
- **Caching**: none.
- **Logging**: a mix of `logging` and `print`. No logging configuration is set in the app.
- **CORS**: `http://localhost:3000` and `:3001` by default (`backend/app/config/settings.py:44`).

## 10. Data model

```mermaid
erDiagram
  users ||--o{ missions : "assigned_agent_id (string)"
  users ||--o{ issues : "assigned_to, created_by (string)"
  users ||--o{ identity_logs : "user_id (string)"
  missions ||--o{ mission_activity : "mission_id (string)"
  kb_pages ||--o{ chroma_chunks : "page_id metadata"
  users {
    ObjectId _id
    string email "unique index"
    string password "bcrypt"
    string role "admin, technician, agent"
    string status "active, suspended"
    int score
    string availability "free, busy, unavailable"
    int active_missions
    string token "login token, plaintext"
    date token_expires_at
  }
  missions {
    ObjectId _id
    string status
    string difficulty "search, hard, insane"
    string assigned_agent_id
    string previous_assigned_agent_id
    array documents "embedded"
  }
  issues {
    ObjectId _id
    int issue_number
    string status
    string priority
    string category
    string assigned_to
    array activity_log "embedded"
    array ai_suggestions "embedded"
  }
  counters {
    string _id "issue_number"
    int seq
  }
  mission_activity {
    ObjectId _id
    string mission_id
    string action
    date timestamp
  }
  identity_logs {
    ObjectId _id
    string user_id
    string status
    date login_time
  }
  kb_pages {
    ObjectId _id
    string category "agent, technician"
    string visibility "stored, not enforced"
    string content
    string long_summary
    string status "indexing, indexed, error"
  }
  chroma_chunks {
    string id "pageid_chunk_n"
    string page_id
    string category
    string country
  }
```

Source: [assets/data-model.mmd](assets/data-model.mmd). MongoDB has no enforced schema; the shapes above come from the insert code: users (`backend/app/identity_vault/services.py:97`), missions (`backend/app/ops_planner/services.py:57`), issues (`backend/app/facility_ops/services.py:132`), documents (`backend/app/knowledge_crystal/services.py:59`).

- Indexes: unique `email` on `users`, plus `email` and `timestamp` on `identity_logs` (`backend/app/database/mongodb.py:53`). Identity logs are sorted by `login_time`, so the `timestamp` indexes do nothing. Missions, issues and documents have no indexes.
- `technician_score` is written on creation and never read; technicians use `score`.
- Admins made by `create_admin.py` have no `score` or `availability` fields.
- ChromaDB metadata must be scalar, so tags are stored as a comma-separated string (`backend/app/knowledge_crystal/services.py:92`).

## 11. External services and APIs

| Service | Used for | Where | If it is down |
|---|---|---|---|
| MongoDB | All records | `backend/app/database/mongodb.py:25` | App does not start |
| Ollama `/api/tags` | Connection check | `backend/app/knowledge_crystal/embedding_service.py:26` | Warning at startup, retried on first use |
| Ollama `/api/embeddings` | Embeddings, 30 s timeout | `backend/app/knowledge_crystal/embedding_service.py:109` | Uploads fail; search returns nothing |
| Ollama `/api/generate` | Summaries and answers, 120 s timeout | `backend/app/knowledge_crystal/services.py:265`, `backend/app/knowledge_crystal/services.py:586` | Summary falls back to raw text; chat sends an `error` event |
| Google Fonts | UI fonts | `frontend/src/index.css:1` | Fallback fonts |

There is no email, payment, queue or cloud AI integration.

## 12. Configuration

Backend settings load from `.env` in the **current directory**, so run the backend from `backend/` (`backend/app/config/settings.py:18`). Names are case-sensitive and unknown names are ignored. None is strictly required to start.

| Name | Where it is read | Purpose | Default | Required |
|---|---|---|---|---|
| `SECRET_KEY` | `backend/app/utils/auth.py:32` | Signs JWTs | Random on each start if empty or a known placeholder (`backend/app/config/settings.py:60`) | Yes in practice |
| `ALGORITHM` | `backend/app/utils/auth.py:32` | JWT algorithm | `HS256` | No |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `backend/app/identity_vault/auth_routes.py:95` | Password-login session length | `1440` | No |
| `MONGODB_URL` | `backend/app/database/mongodb.py:25` | Connection string | `mongodb://127.0.0.1:27017` | No |
| `MONGODB_DB_NAME` | `backend/app/database/mongodb.py:26` | Database name | `sentinelops_nexus` | No |
| `OLLAMA_BASE_URL` | `backend/app/knowledge_crystal/embedding_service.py:21` | Ollama address | `http://127.0.0.1:11434` | No |
| `OLLAMA_MODEL` | `backend/app/knowledge_crystal/services.py:588` | Text model | `llama3.2:1b` | No |
| `OLLAMA_EMBEDDING_MODEL` | `backend/app/knowledge_crystal/embedding_service.py:22` | Embedding model | `nomic-embed-text` | No |
| `CORS_ORIGINS` | `backend/app/main.py:24` | Allowed origins (JSON list) | localhost 3000 and 3001 | No |
| `APP_NAME`, `APP_VERSION` | `backend/app/main.py:16` | API title and version | `SentinelOps Nexus`, `1.1.0` | No |
| `DEFAULT_ADMIN_EMAIL` | `backend/create_admin.py:24` | Admin login | `admin@sentinelops.com` | No |
| `DEFAULT_ADMIN_PASSWORD` | `backend/create_admin.py:28` | Admin password | Random and printed by the scripts if empty or a known placeholder (`backend/app/config/settings.py:67`) | No |
| `DEFAULT_ADMIN_FULLNAME` | `backend/create_admin.py:34` | Admin display name | `Red Ranger - Team Leader` | No |
| `VITE_API_URL` | `frontend/src/services/api.js:2`, `frontend/src/hooks/useWebSocket.js:3`, `frontend/src/services/knowledgeCrystalService.js:1` | Backend address, fixed at build time | `http://127.0.0.1:8000` | For any non-local build |

**Declared in `backend/app/config/settings.py` but never used**, so setting them has no effect: `DEBUG`, `AI_PROVIDER`, `UPLOAD_DIR`, `MAX_FILE_SIZE`, `ALLOWED_EXTENSIONS`, `FRONTEND_URL`, `DEFAULT_ADMIN_USERNAME`.

`AI_PROVIDER` and `DEFAULT_ADMIN_USERNAME` were removed from the README and `backend/.env.example` for that reason.

The README's settings template sets the database name to `sentinel_ops_nexus`, which differs from the code default `sentinelops_nexus`. Adding or removing that line in `.env` silently switches databases.

## 13. Build, run and test

Commands from `README.md` and `frontend/package.json`. There is no CI, Dockerfile, compose file or Makefile. Vite 7 needs Node.js 20.19+ or 22.12+ *(checked against the npm registry, not the repo)*.

```bash
# Backend (needs MongoDB, and Ollama for the knowledge features)
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.2:1b
ollama pull nomic-embed-text
cp .env.example .env          # then edit it
python create_admin.py        # you cannot log in without an admin
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Frontend, http://localhost:3000
cd frontend
npm install
npm run dev                   # also: npm run build, npm run lint, npm run preview
```

`python create_admin.py` prints the password. Copy it: if `DEFAULT_ADMIN_PASSWORD` is empty, a new one is generated on every run. No route changes a password (`PUT /admin/users/{id}` only accepts `status`, `backend/app/identity_vault/admin_routes.py:296`), so rerunning the script with a new `DEFAULT_ADMIN_PASSWORD` is the only way to change the admin's. It replaces the account, so the admin's id changes too.

**What was checked for this document**

| Check | Result |
|---|---|
| Python syntax (`ast.parse`, not a repo command) | 34 of 34 files passed |
| JSX syntax (TypeScript parser, not a repo command) | 46 of 46 files passed |
| Undefined variables (ESLint `no-undef` only, own config) | 1 error: `X` at `frontend/src/pages/FacilityOps.jsx:291` |
| `npm run lint`, `npm run build` | Not run: dependencies are not installed. Pull request 1 reports that the build succeeds and lint has 41 errors |
| Scripts in `backend/tests/` | Not run: they need packages, a live MongoDB and Ollama |

The files in `backend/tests/` are scripts to run by hand. They print PASS or FAIL, contain no assertions and catch exceptions, so they exit successfully even when something fails (`backend/tests/knowledge_crystal/test_access_control.py:120`).

## 14. Things you must know before changing code

### Broken today

1. **Facility issue actions fail from the Facility Ops page.** `IssueResponse` serialises its id as `_id` (`backend/app/facility_ops/models.py:98`), but the page uses `issue.id` without mapping it (`frontend/src/pages/FacilityOps.jsx:91`, `frontend/src/components/FacilityOps/IssueCard.jsx:92`). Assign, View Details and Delete call `/facility-ops/issues/undefined`. `OpsPlanner.jsx` maps the field and `TechnicianDashboard.jsx` uses `_id`, so only this page is affected. *(inferred: FastAPI serialises by alias by default; not run in a browser)*
2. **Opening "Completed" on that page crashes it.** The `X` icon is used but not imported (`frontend/src/pages/FacilityOps.jsx:3`, `frontend/src/pages/FacilityOps.jsx:291`), and the app has no error boundary.
3. **That completed list is always empty anyway.** The page calls `/facility-ops/issues` without `include_completed=true` (`frontend/src/pages/FacilityOps.jsx:57`), which excludes completed issues (`backend/app/facility_ops/services.py:194`).
4. **PDF, Word and image uploads store garbage.** The picker accepts them (`frontend/src/components/UploadDocumentModal.jsx:181`), but the browser reads every file as text and the backend has no parser. Only `.txt` and `.md` work.
5. **Technicians lose their navigation.** Their dashboard passes no `navigation` (`frontend/src/pages/TechnicianDashboard.jsx:112`), and the logo link sends them to the agent dashboard (`frontend/src/components/DashboardLayout.jsx:20`).
6. **The mission success rate is always 0 or 100%.** It divides by missions stored as `failed`, and none ever are (`backend/app/ops_planner/services.py:567`, `backend/app/ops_planner/routes.py:520`).

### Security

1. **Agents can avoid the -25 penalty.** The status route lets the assigned agent send `pending` or `aborted`, which frees them without a score change (`backend/app/ops_planner/services.py:462`, `backend/app/ops_planner/services.py:488`). The UI only offers completed and failed.
2. **Any logged-in user can read every mission** through `/missions`, `/board` and `/missions/{id}/activity`. The `/board` docstring says agents see only their own (`backend/app/ops_planner/routes.py:251`); the code returns all (`backend/app/ops_planner/services.py:521`).
3. **`visibility: private` on documents protects nothing.** It is only an optional filter (`backend/app/knowledge_crystal/routes.py:102`).
4. **The WebSocket checks the JWT but not the account.** A suspended or deleted user can connect until the JWT expires, and any client can join any mission room (`backend/app/ops_planner/routes.py:596`, `backend/app/ops_planner/routes.py:621`). The JWT is also in the URL, where proxies may log it.
5. **Mission uploads have no size or type limit** (`backend/app/ops_planner/services.py:716`). The client's filename goes into the path unsanitised (`backend/app/ops_planner/services.py:712`). *(inferred: on Windows, `..` segments could escape the upload folder; on Linux the missing intermediate folder makes the write fail)*
6. **Password hashing uses bcrypt cost 4**, the minimum and far below the usual 12 (`backend/app/identity_vault/services.py:22`). There is no login rate limit.
7. **30-day login tokens are stored in plain text** on the user (`backend/app/identity_vault/admin_routes.py:86`), and rejected or mistyped ones are written to the log (`backend/app/identity_vault/services.py:316`).
8. **The old default signing key and admin password are public** in git history and in the placeholder lists at `backend/app/config/settings.py:10` and `backend/app/config/settings.py:15`. The code now refuses both, but an admin account created with the old password keeps it. Rotate that password and any deployment's `SECRET_KEY`. No other committed secret was found.
9. **Old uploads and vector data remain in git history** under `backend/uploads/documents/` and `backend/vector_db/`. They are not in the current tree. Their contents were not opened; check them if they might be real.
10. **`X-Forwarded-For` is trusted from anyone**, so logged IP addresses can be faked (`backend/app/identity_vault/auth_routes.py:35`).

### Fragile code

1. **Run one backend process only.** WebSocket rooms are in memory (`backend/app/ops_planner/websocket.py:26`), and without `SECRET_KEY` each process signs with a different key.
2. **Ollama calls block the whole server.** Async handlers use synchronous `requests` for embeddings and summaries (`backend/app/knowledge_crystal/embedding_service.py:108`, `backend/app/knowledge_crystal/services.py:264`). An upload can stall every user for minutes. Only the chat stream uses async `httpx`.
3. **Assignment has a race.** Two simultaneous assignments can both pass the checks, because the write matches on `_id` alone (`backend/app/ops_planner/services.py:362`). Copy the conditional update used for status.
4. **Assigning does not check that the agent is active.** The list hides suspended agents, but the API accepts them (`backend/app/ops_planner/services.py:355`).
5. **A failed document edit removes it from search.** Old chunks are deleted before new ones are embedded (`backend/app/knowledge_crystal/services.py:163`). Edits that change only tags, title or visibility do not update ChromaDB, and the summary is never regenerated.
6. **An Ollama outage looks like "no documents".** `search` returns an empty list when embedding fails (`backend/app/knowledge_crystal/services.py:314`). The chat window logs `error` events to the console without showing them (`frontend/src/components/AIChatModal.jsx:74`).
7. **The WebSocket hook reconnects after you leave the page.** Cleanup closes the socket, whose `onclose` schedules a new connection (`frontend/src/hooks/useWebSocket.js:84`, `frontend/src/hooks/useWebSocket.js:109`). *(inferred: from reading the code)*
8. **Room joins can be lost on first load.** Joins sent before the socket opens are dropped, and only reconnects re-join (`frontend/src/hooks/useWebSocket.js:17`, `frontend/src/hooks/useWebSocket.js:59`).
9. **A malformed WebSocket message leaves a stale client.** Only `WebSocketDisconnect` triggers cleanup (`backend/app/ops_planner/routes.py:650`).
10. **Bad ids return 500, not 400 or 404,** in facility routes, admin user updates and deletes, and document delete (`backend/app/knowledge_crystal/services.py:245`).
11. **Frontend error details are often hidden.** The API client throws `{status, message, body}` (`frontend/src/services/api.js:47`), but several pages read `err.response.data.detail`, an axios shape, and show a generic message (`frontend/src/pages/TechnicianDashboard.jsx:82`).
12. **`resolution_details` is accepted and discarded** (`backend/app/facility_ops/services.py:300`).
13. **String enums print differently in f-strings on Python 3.11+.** Document chunk headers contain `DocumentCategory.AGENT` when created but `agent` after an edit (`backend/app/knowledge_crystal/services.py:41`, `backend/app/knowledge_crystal/services.py:173`). Use `.value` in text.
14. **`test_knowledge_crystal.py` writes to your configured database** and leaves two documents behind on every run (`backend/tests/knowledge_crystal/test_knowledge_crystal.py:30`). The stress test uses its own database, but saves its report to a hardcoded Windows path (`backend/tests/knowledge_crystal/stress_test_rag.py:17`).

### Hardcoded rules

| Rule | Value | Where |
|---|---|---|
| Points | +50 and -25 | `backend/app/ops_planner/services.py:489`, `backend/app/facility_ops/services.py:310` |
| Starting score | 100 | `backend/app/identity_vault/services.py:112` |
| Chat relevance cut-off | 0.5, best match only | `backend/app/knowledge_crystal/services.py:547` |
| Chunk size and overlap | 250 and 50 words | `backend/app/knowledge_crystal/embedding_service.py:38` |
| Login token lifetime | 30 days | `backend/app/identity_vault/admin_routes.py:82` |
| Admin dashboard refresh | 5 seconds | `frontend/src/pages/AdminDashboard.jsx:32` |

### Code comments that do not match the code

`README.md` and `backend/.env.example` were corrected in the same pull request as this document. These comments in the code were not:

| Claim | What the code does |
|---|---|
| WebSocket sends `mission_completed`, `mission_failed`, `document_uploaded` (`backend/app/ops_planner/routes.py:579`) | None is ever sent. A result arrives as `mission_moved` |
| Login via `/auth/ranger/login` (`backend/app/identity_vault/admin_routes.py:44`) | That route does not exist. Use `/auth/login` |
| Agents see only their own missions on `/board` (`backend/app/ops_planner/routes.py:251`) | Everyone gets all missions |
| "Change the default password immediately" (`backend/app/identity_vault/init_admin.py:56`) | No route or page changes a password |

Also easy to misread: `require_role(...)` is unused, and is a ranking, so `require_role("agent")` also admits technicians (`backend/app/utils/dependencies.py:107`).

### Dead code

- Never imported: `frontend/src/components/AdminLayout.jsx` (also has no `return`), `frontend/src/components/KanbanBoard.jsx`, `frontend/src/components/KanbanBoard/`, `frontend/src/components/ui/AlertDialog.jsx`, `frontend/src/components/ui/Popover.jsx`, `frontend/src/pages/index.jsx`.
- API helpers that call missing routes: `knowledgeService`, `suspendUser`, `activateUser` (`frontend/src/services/api.js:193`, `frontend/src/services/api.js:205`).
- `KBChatService.chat_query` is used only by the test scripts. The API uses `chat_query_stream`, a near copy. **Prompt or threshold changes must be made in both** (`backend/app/knowledge_crystal/services.py:402`, `backend/app/knowledge_crystal/services.py:519`).

No text aimed at AI tools was found in the tracked files that were read.

## 15. Change recipes

**Add a backend endpoint.** Follow `POST /missions/{id}/assign`:
1. Add request and response models (`backend/app/ops_planner/models.py:64`).
2. Add a service method; raise `HTTPException` for expected failures (`backend/app/ops_planner/services.py:280`).
3. Add the route with `Depends(get_current_admin)` or `Depends(get_current_user)` (`backend/app/ops_planner/routes.py:163`). Without one it is public.
4. If the response model has an aliased `_id`, map it in the page as `frontend/src/pages/OpsPlanner.jsx:74` does.

**Add a feature module.** Create a package with `routes.py`, `services.py` and `models.py`, then import and mount its router in `backend/app/main.py:55`.

**Add a page.** Follow Users:
1. Create the page in `frontend/src/pages/` inside `DashboardLayout` with a `navigation` prop (`frontend/src/pages/Users.jsx:82`).
2. Register it in `frontend/src/router/routes.jsx:41` with `ProtectedRoute`.
3. Add a link in the right navigation file, such as `frontend/src/components/AdminNavigation.jsx:12`.

**Add a setting.** Add a typed field with a default in `backend/app/config/settings.py:17`, read it from `settings`, and add the name to `backend/.env.example` and the README template.

**Change a stored shape.** There is no migration tool. Read new fields with `.get(name, default)`, as `ranger-stats` does when it adds a missing score (`backend/app/ops_planner/routes.py:749`). Add indexes in `backend/app/database/mongodb.py:49`; they are created at startup.

**Add a live event.** Call `manager.broadcast_to_room`, `send_to_user` or `broadcast` from the service (`backend/app/ops_planner/services.py:395`), then add the type to the list in `frontend/src/pages/OpsPlanner.jsx:46`.

**Change chunking or the embedding model.** Existing vectors become inconsistent. Delete `backend/vector_db`, then re-create every document. No re-index command exists.

## 16. Key modules and functions

| Function | Role | Where |
|---|---|---|
| `get_current_user` | Login check for nearly every route | `backend/app/utils/dependencies.py:19` |
| `UserService.create_user` | Defines the user document | `backend/app/identity_vault/services.py:57` |
| `UserService.validate_token` | Token login, including expiry | `backend/app/identity_vault/services.py:297` |
| `MissionService.assign_mission_to_agent` | Assignment rules | `backend/app/ops_planner/services.py:280` |
| `MissionService.update_mission_status` | Status, scoring, race guard | `backend/app/ops_planner/services.py:401` |
| `ConnectionManager` | WebSocket clients and rooms | `backend/app/ops_planner/websocket.py:13` |
| `FacilityOpsService.submit_outcome` | Repair results and scoring | `backend/app/facility_ops/services.py:284` |
| `KBPageService.create_page` | Upload pipeline | `backend/app/knowledge_crystal/services.py:25` |
| `KBSearchService.search` | Category-filtered search | `backend/app/knowledge_crystal/services.py:293` |
| `KBChatService.chat_query_stream` | Chat endpoint logic | `backend/app/knowledge_crystal/services.py:519` |
| `VectorStoreManager` | ChromaDB wrapper; `search` hides errors as empty results | `backend/app/knowledge_crystal/vector_store.py:13` |
| `APIClient.request` | All frontend REST calls except chat | `frontend/src/services/api.js:9` |
| `useWebSocket` | Live connection | `frontend/src/hooks/useWebSocket.js:6` |

## 17. Glossary

| Term | Meaning |
|---|---|
| Ranger | Any non-admin user. Sometimes used for agents only |
| Identity Vault | The login and user management module |
| Ops Planner | The mission board |
| Facility Ops | Repair tracking |
| Knowledge Crystal, KB | Document store, search and chat |
| Category | `agent` or `technician`: decides which role can read a document |
| Login token | 30-day random string from an admin, swapped for a JWT. Not a JWT itself |
| Availability | Agent state: `free`, `busy` or `unavailable` |
| Mission room | WebSocket group of clients following one mission |
| Aborted | A "deleted" mission. Hidden from the board, still in the database |
| Difficulty | `search`, `hard` or `insane`. A label with no effect on points |

## 18. Assumptions and open questions

**Assumptions**
- *(inferred: from reading only)* Runtime behaviour was not observed, because dependencies were not installed. Pull request 1 describes API tests run against a real MongoDB with a stand-in for Ollama.
- *(inferred: FastAPI default)* `/docs`, `/redoc` and `/openapi.json` are public, since `backend/app/main.py:15` does not disable them.
- *(inferred: unpinned packages)* A fresh install may bring versions the authors never used.

**Open questions**
1. Should technicians and agents be able to read all missions?
2. Should an agent be allowed to return a mission without a penalty?
3. Is `visibility` meant to restrict access?
4. Should failed missions be kept as `failed` so the success rate means something?
5. Is a 1B-parameter model accurate enough? Answer quality has not been measured.

## 19. Where to start

1. `backend/app/main.py`: how everything is mounted, in 73 lines.
2. `backend/app/utils/dependencies.py`: the login and role checks.
3. `backend/app/ops_planner/services.py`: the core rules, and the conditional-update pattern to copy.
4. `backend/app/knowledge_crystal/services.py`: the upload, search and chat pipeline.
5. `frontend/src/router/routes.jsx`: every page and who can open it.
6. `frontend/src/services/api.js`: how the frontend calls the backend, and the shape of its errors.
7. `frontend/src/pages/OpsPlanner.jsx`: the most complete page, with id mapping, modals and live updates.
