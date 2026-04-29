# Automation Hub — Architecture

> **Last updated**: 2026-04-17

---

## Table of Contents

1. [Overview](#overview)
2. [System Architecture Diagram](#system-architecture-diagram)
3. [Directory Structure](#directory-structure)
4. [Services & Responsibilities](#services--responsibilities)
5. [Request Flow](#request-flow)
6. [API Reference](#api-reference)
7. [Database Schema](#database-schema)
8. [Authentication & Authorization](#authentication--authorization)
9. [External Integrations](#external-integrations)
10. [Frontend Architecture](#frontend-architecture)
11. [Configuration & Environment](#configuration--environment)
12. [Docker & Deployment](#docker--deployment)
13. [Tech Stack](#tech-stack)
14. [Security Model](#security-model)
15. [Architectural Patterns](#architectural-patterns)
16. [Key Files](#key-files)

---

## Overview

Automation Hub is a **microservices platform** that hosts and orchestrates AI-powered agent services for ITBD. It provides:

- Centralized **Microsoft SSO** authentication via Azure AD
- Fine-grained **RBAC** (Role-Based Access Control) with per-user permission overrides
- A **dynamic API gateway** that proxies authenticated requests to the correct agent service
- A **React dashboard** for managing agents, users, and roles
- Independently deployable **Python/FastAPI agent services** covering QA, QBR, client analytics, project management, and vector embeddings

---

## System Architecture Diagram

```
                             ┌────────────────────────────────────┐
                             │          Internet / Browser         │
                             └──────────────┬─────────────────────┘
                                            │ HTTPS :443 / HTTP :80
                             ┌──────────────▼─────────────────────┐
                             │            Caddy (Reverse Proxy)    │
                             │         autohub.itbd.dev            │
                             └──┬──────────────┬───────────────────┘
                                │              │
                    /api/*      │              │  /*
                    ┌───────────▼──┐   ┌───────▼──────────┐
                    │  agent-auth  │   │       ui          │
                    │  (Node/      │   │  (React / Vite)   │
                    │  Express)    │   │    :3000           │
                    │  :4000       │   └──────────────────-┘
                    └──────┬───┬──┘
                           │   │
              ┌────────────┘   └────────────────────┐
              │ /api/hub/*                           │ /api/proxy/*
              │                                      │ (dynamic proxy)
   ┌──────────▼──────────┐          ┌───────────────▼─────────────────────┐
   │ automation-hub-     │          │       authorizeAndEnrich             │
   │ service             │          │    (RBAC + session validation)       │
   │ (Node/Express) :4001│          └──────────┬───────────────────────────┘
   └─────────────────────┘                     │ X-Agent-Name header routing
                                               │
             ┌──────────────────┬──────────────┼──────────────┬────────────────┐
             │                  │              │              │                │
  ┌──────────▼────┐  ┌──────────▼────┐  ┌─────▼──────┐  ┌───▼──────────┐  ┌─▼────────────┐
  │agent-client-  │  │agent-digital- │  │agent-      │  │agent-project-│  │agent-data-   │
  │analyzer       │  │qa             │  │digital-qbr │  │manager       │  │embedder      │
  │(Python/       │  │(Python/FastAPI│  │(Python/    │  │(Python/      │  │(Python/      │
  │ FastAPI) :8000│  │ Gunicorn):8003│  │ FastAPI)   │  │ FastAPI):8002│  │ FastAPI):8004│
  └───────┬───────┘  └───────┬───────┘  │:8001       │  └──────────────┘  └──────────────┘
          │                  │          └─────┬──────┘
          └──────────────────┴────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │                             │
   ┌──────────▼──────────┐    ┌─────────────▼──────────┐
   │   PostgreSQL :5432   │    │      Redis :6379        │
   │   (agent_rbac DB)   │    │  (sessions + cache)     │
   └─────────────────────┘    └────────────────────────-┘

   External APIs:
   ┌────────────────┐  ┌──────────────┐  ┌────────────────┐  ┌──────────┐  ┌──────────┐
   │  Azure AD      │  │  Team-GPS    │  │ ConnectWise /  │  │  OpenAI  │  │ Pinecone │
   │  (SSO/OAuth2)  │  │  API (QBR)   │  │ Halo PSA       │  │ (GPT-4o) │  │ (Vector) │
   └────────────────┘  └──────────────┘  └────────────────┘  └──────────┘  └──────────┘
```

---

## Directory Structure

```
automation-hub/
├── agent-authentication/          # SSO gateway & API proxy     (Node.js/Express :4000)
├── agent-client-analyzer/         # Client metrics & reporting  (Python/FastAPI :8000)
├── agent-data-embedder/           # Vector embeddings (RAG)     (Python/FastAPI :8004)
├── agent-digital-qa/              # Ticket QA & AI chatbot      (Python/FastAPI :8003)
├── agent-digital-qbr/             # QBR report generation       (Python/FastAPI :8001)
├── agent-project-manager/         # Project management agent    (Python/FastAPI :8002)
├── automation-hub-service/        # Admin CRUD API              (Node.js/Express :4001)
├── ui/                            # React 18 dashboard          (Vite :3000)
├── Caddyfile                      # Reverse proxy rules
├── docker-compose.yml             # Full stack orchestration
├── init_db.sql                    # PostgreSQL schema (core RBAC)
└── migrate_schema.sql             # Schema migrations
```

---

## Services & Responsibilities

### Infrastructure

| Service | Image | Port | Role |
|---------|-------|------|------|
| **db** | postgres:15 | 5432 | Central `agent_rbac` database; pgcrypto + uuid-ossp |
| **redis** | redis:7-alpine | 6379 | Session store (express-session), cache (LRU 256 MB) |
| **caddy** | caddy:2-alpine | 80/443 | Reverse proxy, TLS termination, path-based routing |

### Node.js Services

#### `agent-authentication` (:4000)
The **API gateway and identity provider** for the entire platform.

- Microsoft SSO via `passport-microsoft` (Azure AD OAuth2)
- Session management via `express-session` → Redis
- `authorizeAndEnrich` middleware enforces RBAC on every `/api/proxy/*` call
- Dynamic proxy routes requests to the correct agent using `X-Agent-Name` request header
- Auto-provisions users on first SSO login (default `user` role)

#### `automation-hub-service` (:4001)
The **admin API** for platform management.

- Full CRUD for agents, agent configurations, users, and roles
- Superadmin-only guard on agent creation/deletion
- Encrypted secret storage via `pgcrypto` (`pgp_sym_encrypt`)
- Prevents removal of last active superadmin

### Python Agent Services

| Agent | Port | Server | Purpose |
|-------|------|--------|---------|
| **agent-client-analyzer** | 8000 | uvicorn | Sync client data from CW/Halo/SharePoint; run metric reports |
| **agent-digital-qa** | 8003 | gunicorn (4 workers) | Ticket quality audits, live QA analysis, AI chatbot |
| **agent-digital-qbr** | 8001 | uvicorn | Generate QBR reports from Team-GPS, CSAT scoring |
| **agent-project-manager** | 8002 | uvicorn | Project management integrations |
| **agent-data-embedder** | 8004 | uvicorn | Vector embeddings via Pinecone, RAG webhook endpoints |

---

## Request Flow

### Authentication flow

```
1. Browser → GET /api/auth/microsoft
2. Caddy → agent-authentication:4000
3. Passport.js → redirect to Azure AD login page
4. Azure AD → callback to /api/auth/microsoft/callback
5. Passport.js → upsert user in PostgreSQL, assign default role
6. express-session → create session in Redis
7. Browser → redirect to dashboard (/)
```

### Authenticated API proxy flow

```
1. React (ui) → POST /api/proxy/audit
   Headers: X-Agent-Name: agent-digital-qa
2. Caddy → agent-authentication:4000
3. authorizeAndEnrich middleware:
   a. Validate session in Redis
   b. Check user status (active/suspended/inactive)
   c. Resolve effective permissions from PostgreSQL
   d. Inject X-User-Name header
4. dynamicProxy → agent-digital-qa:8003/audit
5. Response bubbles back through proxy to browser
```

### Admin API flow

```
1. React (ui) → GET /api/hub/agents
2. Caddy → agent-authentication:4000 (/api/* passthrough)
3. agent-authentication → proxy to automation-hub-service:4001
4. automation-hub-service → query PostgreSQL
5. Response → browser
```

---

## API Reference

### agent-authentication (:4000)

```
GET    /api/auth/microsoft              SSO redirect to Azure AD
GET    /api/auth/microsoft/callback     OAuth2 callback
GET    /api/auth/logout                 Destroy session
GET    /api/auth/me                     Current user + roles + permissions
GET    /api/health                      Liveness probe
POST   /api/proxy/*                     Dynamic proxy (requires X-Agent-Name header)
```

### automation-hub-service (:4001)

```
GET    /api/hub/health

# Agents
GET    /api/hub/agents
POST   /api/hub/agents                  (superadmin only)
PUT    /api/hub/agents/:id              (superadmin only)
DELETE /api/hub/agents/:id              (superadmin only)

# Agent Configs
GET    /api/hub/agents/:id/configs
POST   /api/hub/agents/:id/configs
PUT    /api/hub/agents/:id/configs/:configId
DELETE /api/hub/agents/:id/configs/:configId

# Users
GET    /api/hub/users
GET    /api/hub/users/:id
PUT    /api/hub/users/:id               (status, role assignment)

# Roles & Permissions
GET    /api/hub/roles
GET    /api/hub/roles/permissions
```

### agent-digital-qa (:8003)

```
GET    /qa-health
POST   /audit                           Create QA audit
GET    /audit                           List audits
GET    /dashboard                       Audit statistics
POST   /live-qa                         Live QA analysis
POST   /qa-chat                         AI chatbot (OpenAI GPT-4o)
GET    /api/videos/*                    Azure Video Indexer integration
POST   /webhook/*                       Halo PSA webhook receiver
```

### agent-client-analyzer (:8000)

```
GET    /data-sources/                   List integrations
GET    /configs/                        Metric definitions
GET    /clients/                        Managed clients
POST   /client-metrics/                 Assign metrics to clients
GET    /reports/                        Report history
POST   /reports/run                     Execute report
```

### agent-digital-qbr (:8001)

```
GET    /health
POST   /qbr/generate                    Generate QBR report (Team-GPS data)
GET    /qbr/history                     Report history
```

### agent-data-embedder (:8004)

```
POST   /agent-data-embedder-api/embed   Embed documents into Pinecone
POST   /agent-data-embedder-api/query   RAG query
POST   /webhook/*                       Embedding webhooks
```

---

## Database Schema

### Core RBAC (init_db.sql) — `agent_rbac` database

```sql
roles
  id UUID PK
  name TEXT UNIQUE              -- superadmin, admin, manager, user, readonly
  display_name TEXT
  priority INT                  -- 100=superadmin, 80=admin, 50=manager, 10=user
  is_system BOOL                -- system roles cannot be deleted

permissions
  id UUID PK
  name TEXT UNIQUE              -- agents:read, agents:execute, users:manage, ...
  display_name TEXT
  category TEXT
  action TEXT

role_permissions
  role_id → roles.id
  permission_id → permissions.id

users
  id UUID PK
  azure_oid TEXT UNIQUE         -- Azure AD Object ID
  azure_upn TEXT                -- User Principal Name (email)
  azure_groups TEXT[]           -- Azure group memberships
  display_name TEXT
  status TEXT                   -- active, inactive, suspended, pending
  mfa_enabled BOOL
  mfa_secret TEXT               -- TOTP secret
  last_login_at TIMESTAMPTZ
  login_count INT
  failed_login_count INT
  locked_until TIMESTAMPTZ

user_roles
  user_id → users.id
  role_id → roles.id
  granted_by UUID               -- who assigned the role
  expires_at TIMESTAMPTZ        -- optional expiry

user_permission_overrides
  user_id → users.id
  permission_id → permissions.id
  is_grant BOOL                 -- true=grant beyond role, false=revoke
  expires_at TIMESTAMPTZ

agents
  id UUID PK
  name TEXT UNIQUE              -- internal key (e.g. agent-digital-qa)
  display_name TEXT
  description TEXT
  icon TEXT
  status TEXT                   -- active, inactive, maintenance
  version TEXT
  tags TEXT[]

agent_configs
  id UUID PK
  agent_id → agents.id
  key TEXT
  value TEXT                    -- encrypted via pgcrypto if is_secret=true
  is_secret BOOL

-- Computed view used by RBAC middleware
vw_user_effective_permissions   -- resolves role grants + overrides per user
```

### agent-digital-qa schema

```sql
ticket_audits
  id UUID PK
  ticket_id TEXT
  team TEXT
  client_name TEXT
  agent_id TEXT                 -- technician
  scores JSONB                  -- [{parameter_id, parameter_name, score, reasoning}]
  total_score NUMERIC
  percentage NUMERIC
  grade TEXT
  audited_at TIMESTAMPTZ

halo_alerts
  id UUID PK
  alert_type TEXT
  payload JSONB
  streak_length INT
  created_at TIMESTAMPTZ
```

### agent-client-analyzer schema

```sql
integration_definitions
  id UUID PK
  name TEXT                     -- microsoft_graph, connectwise, halo_psa, openai, ...
  auth_type TEXT                -- oauth2, api_key, bearer_token, basic_auth, ...
  config_schema JSONB

clients
  id UUID PK
  external_id TEXT
  name TEXT
  source_integration TEXT

metric_definitions
  id UUID PK
  name TEXT
  description TEXT
  is_system BOOL

client_metrics
  client_id → clients.id
  metric_id → metric_definitions.id
  enabled BOOL

report_runs
  id UUID PK
  client_id → clients.id
  triggered_by TEXT
  status TEXT
  result JSONB
  created_at TIMESTAMPTZ
```

---

## Authentication & Authorization

### SSO Flow

```
User → Azure AD (OAuth2) → Passport.js callback
→ Upsert user in PostgreSQL (auto-provision on first login)
→ Create express-session (stored in Redis)
→ Return session cookie (httpOnly, sameSite=lax)
```

### RBAC Model

```
Role Priority Hierarchy:
  superadmin (100) > admin (80) > manager (50) > user (10) > readonly (5)

Effective Permission Resolution (vw_user_effective_permissions):
  1. Collect all permissions granted by user's active roles
  2. Apply user_permission_overrides (grant or revoke)
  3. Time-bound assignments respected (expires_at)

Enforcement point: authorizeAndEnrich middleware in agent-authentication
  - Validates session exists and user is active
  - Queries effective permissions
  - Injects X-User-Name header into proxied request
  - Returns 401/403 if auth fails
```

### Permission Catalog

| Permission | Description |
|-----------|-------------|
| `agents:read` | View agent list and details |
| `agents:execute` | Call agent APIs via proxy |
| `agents:manage` | Register/update agents (admin) |
| `users:read` | View user list |
| `users:manage` | Assign roles, update user status |
| `configs:read` | View agent configs |
| `configs:manage` | Create/update/delete configs |

---

## External Integrations

| Service | Used By | Auth Method | Purpose |
|---------|---------|------------|---------|
| **Microsoft Azure AD** | agent-authentication | OAuth2 (Passport.js) | SSO login, user identity |
| **Team-GPS API** | agent-digital-qbr | API Key | QBR trend scorecard, CSAT scores |
| **ConnectWise Manage** | agent-client-analyzer | OAuth2 / API Key | Client & ticket data sync |
| **Halo PSA** | agent-client-analyzer, agent-digital-qa | API Key | Client data, webhook alerts |
| **SharePoint** | agent-client-analyzer | OAuth2 | Document storage |
| **OpenAI (GPT-4o-mini)** | agent-digital-qa, agent-client-analyzer | API Key | QA chatbot, data extraction |
| **Azure Video Indexer** | agent-digital-qa | API Key | Video content QA analysis |
| **Pinecone** | agent-data-embedder | API Key | Vector store for RAG |

---

## Frontend Architecture

### Directory Layout

```
ui/src/
├── App.jsx                          # Root router (React Router v7)
├── contexts/
│   └── AuthContext.jsx              # SSO state, user object, permission list
├── components/
│   ├── ProtectedRoute.jsx           # Auth gate (redirects to /login)
│   ├── Layout.jsx                   # Shell: sidebar + header
│   └── ModalPortal.jsx
├── features/
│   ├── auth/
│   │   └── Login.jsx                # SSO login page
│   ├── dashboard/
│   │   └── AppsPage.jsx             # Agent catalogue + registration UI
│   ├── settings/
│   │   └── SettingsPage.jsx         # User & role management
│   ├── agent-client-analyzer/       # Client metrics & reports UI
│   ├── agent-digital-qa/            # QA audit & chatbot UI
│   ├── agent-digital-qbr/           # QBR dashboard UI
│   └── agent-project-manager/       # Project management UI
└── lib/
    └── apiClient.js                 # createAgentClient() factory
```

### Key Patterns

**`createAgentClient(agentName)`** — Axios factory that:
1. Prefixes all requests with `/api/proxy`
2. Injects `X-Agent-Name: <agentName>` header
3. Injects `X-User-Name` from session storage
4. Allows each feature module to call its agent as if it were a local API

**AuthContext** — fetches `/api/auth/me` on load, exposes:
- `user` object (display name, email, roles)
- `permissions` list
- `isAuthenticated` boolean
- `logout()` helper

**ProtectedRoute** — wraps all authenticated routes; redirects unauthenticated users to `/login`.

### Tech Stack

| Library | Version | Role |
|---------|---------|------|
| React | ^18.3 | UI framework |
| React Router | ^7.13 | Client-side routing |
| Vite | ^5.4 | Dev server & bundler |
| Tailwind CSS | ^4.2 | Utility-first styling |
| Axios | ^1.13 | HTTP client |
| Recharts | ^3.8 | Analytics charts |
| Lucide React | latest | Icon set |
| @dnd-kit | latest | Drag-and-drop UI |

---

## Configuration & Environment

### Caddyfile routing rules

```
autohub.itbd.dev {
  /qa-health                     → agent-digital-qa:8003
  /api/videos/*                  → agent-digital-qa:8003
  /webhook/*                     → agent-digital-qa:8003
  /agent-data-embedder-api/*     → agent-data-embedder:8004
  /api/*                         → agent-authentication:4000
  /*                             → ui:3000
}
```

### Environment variables

**agent-authentication**

| Variable | Description |
|---------|-------------|
| `MICROSOFT_CLIENT_ID` | Azure AD app client ID |
| `MICROSOFT_CLIENT_SECRET` | Azure AD app secret |
| `MICROSOFT_CALLBACK_URL` | OAuth callback URL |
| `MICROSOFT_TENANT_ID` | Azure AD tenant |
| `SESSION_SECRET` | express-session signing secret |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | PostgreSQL connection |
| `REDIS_URL` | Redis connection string |

**agent-digital-qbr**

| Variable | Description |
|---------|-------------|
| `API_URL` | Team-GPS trend scorecard endpoint |
| `CSAT_API_URL` | Team-GPS CSAT endpoint |
| `API_KEY` | Team-GPS API token |
| `TEAM_GPS_CACHE_TTL_SECONDS` | Cache duration (default: 300s) |

**agent-digital-qa**

| Variable | Description |
|---------|-------------|
| `OPENAI_API_KEY` | GPT-4o access |
| `AZURE_VIDEO_INDEXER_*` | Video Indexer credentials |
| `REDIS_URL` | Cache connection |
| `DB_*` | PostgreSQL connection |

---

## Docker & Deployment

### Services summary

| Service | Base Image | Port | Startup Command |
|---------|-----------|------|----------------|
| db | postgres:15 | 5432 | Initialized with `init_db.sql` |
| redis | redis:7-alpine | 6379 | Health checked via `PING` |
| caddy | caddy:2-alpine | 80/443 | Caddyfile mounted |
| ui | node:22-alpine | 3000 | `npm run dev` |
| agent-authentication | node:18-slim | 4000 | `npm start` |
| automation-hub-service | node:18-slim | 4001 | `node server.js` |
| agent-client-analyzer | python:3.11-slim | 8000 | `uvicorn main:app --host 0.0.0.0 --port 8000` |
| agent-digital-qa | python:3.11-slim | 8003 | `gunicorn main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8003` |
| agent-digital-qbr | python:3.11-slim | 8001 | `uvicorn main:app` |
| agent-project-manager | python:3.11-slim | 8002 | `uvicorn main:app` |
| agent-data-embedder | python:3.11-slim | 8004 | `uvicorn main:app` |

### Network & Volumes

```yaml
networks:
  agent-net: bridge   # All containers communicate internally

volumes:
  postgres_data       # Persistent DB storage
  caddy_data          # TLS cert cache
  caddy_config        # Caddy runtime config
```

### Startup Order

```
PostgreSQL (health check) → Redis (health check) → agent-authentication → automation-hub-service
→ ui → Caddy → [all agent services]
```

### Deployment Domains

| Domain | Purpose |
|--------|---------|
| `autohub.itbd.dev` | Primary (HTTPS via Caddy auto-cert) |
| `itbd-autohub.eastus.cloudapp.azure.com` | Legacy Azure hostname (permanent redirect) |
| `http://localhost` | Local development |

---

## Tech Stack

### Backend (Node.js services)

| Package | Version | Purpose |
|---------|---------|---------|
| express | ^4.19 / ^5.2 | Web framework |
| passport + passport-microsoft | latest | Microsoft SSO |
| express-session | latest | Session management |
| http-proxy-middleware | latest | Dynamic reverse proxy |
| pg | latest | PostgreSQL client |
| cors | latest | CORS headers |
| dotenv | latest | Environment config |

### Agent Services (Python)

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.115–0.135 | Web framework |
| uvicorn | latest | ASGI server |
| gunicorn | latest | Production process manager (agent-digital-qa) |
| pydantic | latest | Data validation |
| sqlalchemy | latest | ORM |
| psycopg2-binary | latest | PostgreSQL adapter |
| openai | ≥1.14 | GPT API calls |
| httpx | latest | Async HTTP client |
| redis | latest | Cache/session |
| pinecone | latest | Vector embeddings |
| azure-storage-blob | latest | Azure storage |
| pymupdf, pandas, openpyxl, python-pptx | latest | Document processing |

### Database Extensions

| Extension | Purpose |
|---------|---------|
| `pgcrypto` | Symmetric encryption for agent secrets |
| `uuid-ossp` | UUID generation (`uuid_generate_v4()`) |

---

## Security Model

| Layer | Mechanism |
|-------|----------|
| **Transport** | HTTPS via Caddy (auto TLS cert) |
| **Identity** | Microsoft Azure AD SSO (OAuth2) — no passwords stored |
| **Sessions** | Signed cookies (httpOnly, sameSite=lax); stored in Redis |
| **Authorization** | RBAC enforced at API gateway before every proxy call |
| **Account lockout** | `locked_until` column; increments `failed_login_count` |
| **MFA** | Schema supports TOTP (`mfa_enabled`, `mfa_secret`) |
| **Secret storage** | Agent secrets encrypted with pgcrypto in PostgreSQL |
| **Superadmin safety** | Cannot remove last active superadmin (DB enforced) |
| **User status** | Inactive/suspended users rejected at gateway |
| **Internal trust** | `X-User-Name` header injected by gateway; agent services trust it |

---

## Architectural Patterns

### Microservices
Each agent is an independently deployable service with its own container, port, and database schema. Services communicate only through the API gateway.

### API Gateway (agent-authentication)
Single entry point for all agent traffic. Handles SSO, RBAC, session validation, and dynamic proxy routing based on the `X-Agent-Name` header — decoupling the frontend from all backend topology.

### Proxy Client (createAgentClient)
Frontend abstraction that hides the proxy path and header injection. Each feature module gets a pre-configured Axios instance pointing to its agent, making feature code clean and portable.

### RBAC with Time-Bound Overrides
Role grants and per-user permission overrides can both carry an `expires_at` timestamp. Effective permissions are resolved at request time via the `vw_user_effective_permissions` view.

### Auto-Provisioning via SSO
First-time SSO login auto-creates the user with a default `user` role. Admins escalate roles via the settings UI.

### Encrypted Configuration Storage
Each agent's secrets (API keys, credentials) are stored in the `agent_configs` table encrypted via `pgp_sym_encrypt` (pgcrypto). The platform never stores plaintext secrets.

### Feature Modules (Frontend)
Each agent has its own `features/agent-*/` folder with independent routing, components, and API client. Mounted under `/agents/:agentName/*` in the main router.

---

## Key Files

| File | Purpose |
|------|---------|
| [`init_db.sql`](init_db.sql) | Core RBAC + agent schema — source of truth for DB structure |
| [`migrate_schema.sql`](migrate_schema.sql) | Incremental schema migrations |
| [`Caddyfile`](Caddyfile) | Reverse proxy routing rules |
| [`docker-compose.yml`](docker-compose.yml) | Full stack orchestration |
| [`agent-authentication/server.js`](agent-authentication/server.js) | SSO gateway entry point |
| [`agent-authentication/config/passport.js`](agent-authentication/config/passport.js) | Microsoft OAuth2 strategy |
| [`agent-authentication/middleware/authorizeAndEnrich.js`](agent-authentication/middleware/authorizeAndEnrich.js) | RBAC enforcement middleware |
| [`automation-hub-service/server.js`](automation-hub-service/server.js) | Admin API entry point |
| [`ui/src/App.jsx`](ui/src/App.jsx) | Frontend routing |
| [`ui/src/contexts/AuthContext.jsx`](ui/src/contexts/AuthContext.jsx) | Auth state management |
| [`ui/src/lib/apiClient.js`](ui/src/lib/apiClient.js) | Agent proxy client factory |
| [`agent-digital-qa/main.py`](agent-digital-qa/main.py) | QA audit + AI chatbot service |
| [`agent-client-analyzer/main.py`](agent-client-analyzer/main.py) | Client data & metrics service |
| [`agent-digital-qbr/main.py`](agent-digital-qbr/main.py) | QBR report generation service |
| [`agent-data-embedder/main.py`](agent-data-embedder/main.py) | Pinecone vector embeddings service |
