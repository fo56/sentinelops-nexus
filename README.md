# SentinelOps Nexus

> Enterprise-grade intelligence operations management with secure, locally-executed AI document analysis.

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)
![React 19](https://img.shields.io/badge/React-19.2-cyan)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-orange)
![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-black)

## Table of Contents
- [Background](#background)
- [Architecture](#architecture)
- [Key Design Decisions](#key-design-decisions)
- [Install](#install)
- [Usage](#usage)
- [Testing](#testing)
- [API](#api)
- [Limitations](#limitations)
- [Contributing](#contributing)
- [License](#license)

## Background

Modern intelligence units lack a unified platform that combines secure mission planning with intelligent document retrieval. SentinelOps was built to solve critical industry pain points:
- **Cloud Security Risks**: Existing AI solutions expose classified operational data to external cloud providers. SentinelOps solves this by delivering a local [Retrieval-Augmented Generation (RAG)](https://en.wikipedia.org/wiki/Retrieval-augmented_generation) pipeline. Documents and questions go only to the Ollama server you configure. The web interface does load its fonts from Google Fonts.
- **Weak Access Controls**: Standard vector databases fail to enforce strict [Role-Based Access Controls (RBAC)](https://en.wikipedia.org/wiki/Role-based_access_control) at the search layer. SentinelOps enforces role-aware isolation before the LLM even sees the data.
- **Fragmented Tools**: Teams juggle separate tools for task management and document search. SentinelOps integrates intelligent retrieval seamlessly into a comprehensive [Kanban](https://en.wikipedia.org/wiki/Kanban_(development))-style mission planner.

## Architecture

SentinelOps is built using a modern stack split across three distinct layers:

1. **Client Layer (Frontend)**: A React Single Page Application (SPA) built with Vite, utilizing React Context for global state and React Router for role-based dashboard routing (Admin, Agent, Technician).
2. **Gateway & Service Layer (Backend)**: A FastAPI application running on Python 3.11+. It handles JWT authentication via a unified RBAC system (`app/utils/dependencies.py`), robust request validation, WebSocket messages for real-time mission updates with automatic reconnection rehydration, and orchestrates business logic across domains (Identity, Ops Planner, Facility Ops).
3. **Data & AI Layer**:
   - **MongoDB**: Primary document store for users, missions, and facility issues.
   - **ChromaDB**: Vector database storing document chunk embeddings on disk, in `backend/vector_db/`.
   - **Ollama**: Local execution environment running `llama3.2:1b` for rapid generation and `nomic-embed-text` for semantic vectors.

## Key Design Decisions

- **Zero-Trust AI Retrieval**: Instead of relying on the LLM to filter sensitive information, strict RBAC metadata filters are enforced at the [ChromaDB](https://www.trychroma.com/) query level. Agents and technicians only match documents in their own category, so other documents never reach the LLM. Admins search every category.
- **Aggressive Hallucination Prevention**: The RAG pipeline enforces a similarity threshold. If the best match scores below 0.5, the system instantly short-circuits to a fallback response, saving CPU cycles and reducing hallucinations.
- **Pre-computed Semantic Context**: During ingestion, the document's title, category and country are added to the start of every text chunk before it is embedded, and one summary is generated and stored. This avoids the O(N) anti-pattern of running secondary LLM calls to summarize points during real-time retrieval.
- **Local AI Execution**: All embeddings and generative models run via [Ollama](https://ollama.ai/), on the same machine by default. If you point `OLLAMA_BASE_URL` at another host, document text is sent there.

## Install

### Prerequisites
- Python 3.11 or higher
- Node.js 20.19+ or 22.12+ (required by Vite 7) and npm
- MongoDB (local instance or MongoDB Atlas)
- Ollama installed and running locally

### Environment Variables
Copy `backend/.env.example` to `backend/.env` and fill in your values. **Never commit real secrets.** The backend reads `.env` from the directory it is started in, so always run it from `backend/`.

```env
# backend/.env.example
# MongoDB Configuration
MONGODB_URL=mongodb://localhost:27017/
MONGODB_DB_NAME=sentinel_ops_nexus

# Ollama Settings
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:1b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text

# Frontend addresses allowed to call the API (JSON list)
CORS_ORIGINS=["http://localhost:3000","http://localhost:3001"]

# JWT Authentication
# Generate with: python -c "import secrets; print(secrets.token_urlsafe(48))"
SECRET_KEY=
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Default Admin Credentials, used by create_admin.py. Log in with the email.
DEFAULT_ADMIN_EMAIL=admin@sentinelops.com
# At least 8 characters. Leave empty to have the script generate and print one
DEFAULT_ADMIN_PASSWORD=
DEFAULT_ADMIN_FULLNAME=Red Ranger - Team Leader
```

If `SECRET_KEY` is empty, the backend generates a temporary one at each start, and everyone has to log in again after a restart.

The frontend calls `http://127.0.0.1:8000` by default. To use another backend address, copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_API_URL`. It is fixed when the frontend is built.

### Installation Steps

1. **Clone and Backend Setup**:
```bash
git clone https://github.com/fo56/sentinelops-nexus.git
cd sentinelops-nexus/backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # On Windows: copy .env.example .env
```
Then edit `.env` as described above.

2. **Start Ollama & Pull Models**:
   Run `ollama serve` in its own terminal, unless Ollama already runs as a background service. Then:
```bash
ollama pull llama3.2:1b
ollama pull nomic-embed-text
```

3. **Create the Admin Account** (from `backend/`, with MongoDB running and the virtual environment active):
```bash
python create_admin.py
```
The script prints the email and password to log in with. Copy the password: if `DEFAULT_ADMIN_PASSWORD` is empty, a new one is generated on every run. The script **replaces** any user that already has the default admin email. There is no change-password feature, so running it again is also how you change the admin password.

4. **Frontend Setup**:
```bash
cd ../frontend
npm install
```

## Usage

Start both the backend and frontend development servers, each in its own terminal. MongoDB must be running, or the backend does not start. Without Ollama the backend starts, but document upload, search and chat do not work.

**Run the Backend**:
```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Run the Frontend**:
```bash
cd frontend
npm run dev
```

Navigate to `http://localhost:3000` to access the application. Log in with the email and password printed by `create_admin.py` to begin provisioning Agents and Technicians.

## Testing

There is no automated test suite. `backend/tests/knowledge_crystal/` holds scripts to run by hand, which need MongoDB and Ollama with both models pulled. They have no assertions, so read their output to judge the result.

Run the knowledge crystal stress test, which probes the RAG role filters:
```bash
cd backend
python -m tests.knowledge_crystal.stress_test_rag
```
This script seeds synthetic documents across multiple categories and attempts cross-category leak queries, then writes a report of what each role retrieved. It uses its own database (`<MONGODB_DB_NAME>_stress_test`) and a temporary vector store. The report path, `ARTIFACT_PATH` at the top of the script, is hardcoded to one Windows machine, so change it first.

The other two scripts, `test_access_control` and `test_knowledge_crystal`, use your configured database. The second one leaves two sample documents behind on each run.

## API

The backend provides extensive RESTful endpoints. A full interactive OpenAPI specification is available at `http://localhost:8000/docs` when the server is running. 

### Identity Vault
- `POST /auth/login` - Log in with email and password, returns a JWT
- `POST /auth/token-login` - Log in with the 30-day token issued when a user is created
- `GET /auth/validate?token=` - Validate the token given in the query
- `GET /auth/me` - Fetch authenticated user profile
- `POST /admin/create-user` - Provision new users (Admin only)
- `GET /admin/users` - List users (Admin only)
- `PUT /admin/users/{user_id}/suspend`, `PUT /admin/users/{user_id}/activate` - Suspend or reactivate a user (Admin only)
- `DELETE /admin/users/{user_id}` - Delete a user (Admin only)
- `GET /admin/identity-logs` - Login history (Admin only)

### Knowledge Crystal (RAG)
- `POST /kb/create` - Add and embed a document (Admin only). The web interface uses this one
- `POST /kb/upload-document` - Same, with the text passed as the `file_content` query parameter (Admin only)
- `POST /kb/chat` - Streaming natural language query against the vector store (unified RAG + chat endpoint)
- `GET /kb/search` - Semantic search with role-based filtering
- `GET /kb/pages` - List stored knowledge pages
- `DELETE /kb/page/{page_id}` - Wipe a document and its embeddings (Admin only)

### Ops Planner
- `POST /api/ops-planner/missions` - Create a new mission (Admin only)
- `POST /api/ops-planner/missions/{id}/assign` - Assign a mission to a free agent (Admin only)
- `PATCH /api/ops-planner/missions/{id}/status` - Update Kanban state (Admin or the assigned agent). Sent over WebSocket to clients in that mission's room
- `GET /api/ops-planner/my-work` - Fetch missions assigned to the current agent (Agent only)
- `WS /api/ops-planner/ws?token=` - Real-time WebSocket with mission room subscriptions (`join_mission`/`leave_mission`)

### Facility Ops
- `POST /facility-ops/issues` - Report a facility issue (Admin or Agent)
- `GET /facility-ops/issues` - List open issues. Technicians see only their own. Add `include_completed=true` for completed ones
- `POST /facility-ops/issues/{id}/assign` - Assign a technician (Admin only)
- `POST /facility-ops/issues/{id}/outcome` - Submit the result and notes (the assigned technician)


## Limitations

- **CPU Latency**: Embedding large documents or executing complex LLM queries relies entirely on local compute. Without a dedicated GPU, initial document ingestion and RAG answers may take 10-15 seconds. Other requests can stall while a document is being embedded or summarized.
- **Manual Re-indexing**: The ChromaDB store persists to disk (`backend/vector_db/`). Changing the chunking logic or the embedding model means deleting that folder and adding every document again. There is no re-index command.
- **Text Documents Only**: The upload window also accepts PDF, Word and image files, but their text is not extracted. Use `.txt` or `.md`.
- **Single Process**: WebSocket rooms live in memory, so run one backend process only.
- **Known Problems**: Some features do not work yet, including assigning, viewing and deleting issues on the Facility Ops page. See section 14 of [CODEBASE_KNOWLEDGE.md](codebase-analysis-docs/CODEBASE_KNOWLEDGE.md), which also explains the code in depth.

## Contributing

Questions, issues, and pull requests are welcome! Please open an issue on GitHub to discuss proposed changes before submitting a PR.
Ensure that any new endpoints include appropriate RBAC guards via `Depends(get_current_admin)` or `Depends(get_current_user)` from `app/utils/dependencies.py`. An endpoint without one is public. `require_role(...)` is a ranking (admin, technician, agent), so `require_role("agent")` also admits technicians.

## License

UNLICENSED
