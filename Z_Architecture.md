# Automation Hub — Complete Architecture Document

> **Last Updated:** April 5, 2026
> **Version:** 1.0

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [High-Level Architecture](#2-high-level-architecture)
3. [System Components Overview](#3-system-components-overview)
4. [Infrastructure & Networking](#4-infrastructure--networking)
   - 4.1 [Docker Compose Orchestration](#41-docker-compose-orchestration)
   - 4.2 [Network Topology](#42-network-topology)
   - 4.3 [Reverse Proxy (Caddy)](#43-reverse-proxy-caddy)
5. [Database Layer](#5-database-layer)
   - 5.1 [Core RBAC Schema](#51-core-rbac-schema)
   - 5.2 [Agent Configuration Tables](#52-agent-configuration-tables)
   - 5.3 [Client Analyzer Agent Schema](#53-client-analyzer-agent-schema)
   - 5.4 [Digital QA Agent Schema](#54-digital-qa-agent-schema)
   - 5.5 [Helper Views & Triggers](#55-helper-views--triggers)
6. [Authentication & Authorization](#6-authentication--authorization)
   - 6.1 [Microsoft SSO (Azure AD)](#61-microsoft-sso-azure-ad)
   - 6.2 [Session Management](#62-session-management)
   - 6.3 [RBAC Model](#63-rbac-model)
   - 6.4 [Permission Resolution](#64-permission-resolution)
7. [API Gateway (agent-authentication)](#7-api-gateway-agent-authentication)
   - 7.1 [Auth Routes](#71-auth-routes)
   - 7.2 [Auth Middleware (RBAC Guard)](#72-auth-middleware-rbac-guard)
   - 7.3 [Dynamic Reverse Proxy](#73-dynamic-reverse-proxy)
8. [Automation Hub Service (Admin API)](#8-automation-hub-service-admin-api)
   - 8.1 [User Management](#81-user-management)
   - 8.2 [Role & Permission Management](#82-role--permission-management)
   - 8.3 [Agent Registration & Configuration](#83-agent-registration--configuration)
9. [Frontend (UI)](#9-frontend-ui)
   - 9.1 [Technology Stack](#91-technology-stack)
   - 9.2 [Application Structure](#92-application-structure)
   - 9.3 [Auth Flow (Client-Side)](#93-auth-flow-client-side)
   - 9.4 [API Client & Proxy Pattern](#94-api-client--proxy-pattern)
   - 9.5 [Feature Modules](#95-feature-modules)
10. [Agent Microservices](#10-agent-microservices)
    - 10.1 [agent-client-analyzer](#101-agent-client-analyzer)
    - 10.2 [agent-digital-qbr](#102-agent-digital-qbr)
    - 10.3 [agent-digital-qa](#103-agent-digital-qa)
    - 10.4 [agent-project-manager](#104-agent-project-manager)
11. [New Agent App Enrollment (Complete Guide)](#11-new-agent-app-enrollment-complete-guide)
    - 11.1 [Step 1 — Create the Agent Service](#111-step-1--create-the-agent-service)
    - 11.2 [Step 2 — Containerize with Docker](#112-step-2--containerize-with-docker)
    - 11.3 [Step 3 — Register in docker-compose.yml](#113-step-3--register-in-docker-composeyml)
    - 11.4 [Step 4 — Register in the Proxy Middleware](#114-step-4--register-in-the-proxy-middleware)
    - 11.5 [Step 5 — Add Frontend Feature Module](#115-step-5--add-frontend-feature-module)
    - 11.6 [Step 6 — Register the Agent via the UI](#116-step-6--register-the-agent-via-the-ui)
    - 11.7 [Step 7 — Configure Agent Settings](#117-step-7--configure-agent-settings)
    - 11.8 [Enrollment Checklist](#118-enrollment-checklist)
12. [Request Lifecycle (End-to-End)](#12-request-lifecycle-end-to-end)
13. [Environment Variables Reference](#13-environment-variables-reference)
14. [Port Allocation Map](#14-port-allocation-map)
15. [Technology Stack Summary](#15-technology-stack-summary)
16. [Deployment & Domain Configuration](#16-deployment--domain-configuration)
17. [Security Considerations](#17-security-considerations)
18. [Appendix — Entity Relationship Diagram (Text)](#18-appendix--entity-relationship-diagram-text)

---

## 1. Executive Summary

**Automation Hub** is a microservices-based platform that provides a centralized dashboard for managing, orchestrating, and securely routing traffic to multiple **agent** applications. Each agent is an independent microservice performing a specialized business function (e.g., client analytics, quality assurance, quarterly business reviews, project management).

The platform provides:
- **Microsoft SSO** via Azure AD for single sign-on
- **Role-Based Access Control (RBAC)** with hierarchical roles, fine-grained permissions, and per-user overrides
- A **dynamic API gateway** that reverse-proxies requests to agent containers based on HTTP headers
- A **React dashboard** for agent registration, user management, and launching agent UIs
- **Encrypted configuration storage** per agent (via PostgreSQL `pgcrypto`)

---

## 2. High-Level Architecture

```
                          ┌──────────────────────────────────────────┐
                          │              Internet / User             │
                          └────────────────────┬─────────────────────┘
                                               │
                                               ▼
                          ┌──────────────────────────────────────────┐
                          │        Caddy (Reverse Proxy)             │
                          │  Ports 80 / 443  (autohub.itbd.dev)      │
                          │                                          │
                          │  /api/*       → agent-authentication:4000│
                          │  /webhook/*   → agent-digital-qa:8003    │
                          │  /api/videos/*→ agent-digital-qa:8003    │
                          │  /qa-health   → agent-digital-qa:8003    │
                          │  /*           → ui:3000                  │
                          └─────────┬──────────┬─────────────────────┘
                                    │          │
                     ┌──────────────┘          └──────────────┐
                     ▼                                        ▼
        ┌──────────────────────┐                 ┌──────────────────┐
        │   UI (React/Vite)    │                 │ agent-auth:4000  │
        │   Port 3000          │                 │ (API Gateway)    │
        │   Dashboard, Agent   │                 │ SSO, Session,    │
        │   Feature Modules    │                 │ RBAC, Proxy      │
        └──────────────────────┘                 └────────┬─────────┘
                                                          │
                                    ┌─────────────────────┼──────────────────────┐
                                    │                     │                      │
                        /api/proxy + X-Agent-Name header routing                 │
                                    │                     │                      │
                     ┌──────────────▼──┐   ┌──────────────▼──┐   ┌──────────────▼──────┐
                     │ automation-hub  │   │ agent-client-   │   │ agent-digital-      │
                     │ service :4001   │   │ analyzer :8000  │   │ qbr :8001           │
                     │ (Admin API)     │   │ (FastAPI)       │   │ (FastAPI)           │
                     └────────┬────────┘   └────────┬────────┘   └────────┬────────────┘
                              │                     │                      │
                     ┌────────▼────────┐   ┌────────▼────────┐   ┌────────▼────────────┐
                     │ agent-project-  │   │ agent-digital-  │   │                      │
                     │ manager :8002   │   │ qa :8003        │   │   PostgreSQL :5432   │
                     │ (FastAPI)       │   │ (FastAPI)       │   │   Database: agent_   │
                     └─────────────────┘   └─────────────────┘   │   rbac               │
                                                                  └──────────────────────┘
```

---

## 3. System Components Overview

| Component | Type | Language / Framework | Port | Description |
|---|---|---|---|---|
| **db** | Database | PostgreSQL 15 | 5432 | Central database for RBAC, users, agents, configs |
| **caddy** | Reverse Proxy | Caddy 2 (Alpine) | 80, 443 | TLS termination, request routing |
| **ui** | Frontend SPA | React 18 + Vite 5 + Tailwind 4 | 3000 | Dashboard and agent feature modules |
| **agent-authentication** | API Gateway | Node.js 18 + Express 4 | 4000 | SSO, session, RBAC guard, dynamic proxy |
| **automation-hub-service** | Admin API | Node.js 18 + Express 5 | 4001 | User/role/agent CRUD management |
| **agent-client-analyzer** | Agent Service | Python 3.11 + FastAPI | 8000 | Client reporting, integrations, metrics |
| **agent-digital-qbr** | Agent Service | Python 3.11 + FastAPI | 8001 | Quarterly business review generation |
| **agent-project-manager** | Agent Service | Python 3.11 + FastAPI | 8002 | Project tracking and management |
| **agent-digital-qa** | Agent Service | Python 3.11 + FastAPI | 8003 | Service call QA, AI auditing, video indexing |

---

## 4. Infrastructure & Networking

### 4.1 Docker Compose Orchestration

All services are orchestrated via a single `docker-compose.yml` at the repository root. Key patterns:

- **All services** join the `agent-net` bridge network for inter-container DNS resolution.
- **PostgreSQL** uses a named volume (`postgres_data`) for persistence and initializes via `init_db.sql` mounted into `/docker-entrypoint-initdb.d/`.
- **Caddy** stores TLS certificates in `caddy_data` and config in `caddy_config`.
- Services that need credentials use `.env` files (`env_file`) or inline `environment` blocks.
- All agent services `depends_on` the database with `condition: service_healthy` to guarantee DB readiness.

### 4.2 Network Topology

```
┌─────────────────── agent-net (bridge) ───────────────────┐
│                                                           │
│  caddy ←→ ui                                              │
│  caddy ←→ agent-authentication                            │
│  caddy ←→ agent-digital-qa (direct webhook/video routes)  │
│                                                           │
│  agent-authentication ←→ automation-hub-service            │
│  agent-authentication ←→ agent-client-analyzer             │
│  agent-authentication ←→ agent-digital-qbr                 │
│  agent-authentication ←→ agent-project-manager             │
│  agent-authentication ←→ agent-digital-qa                  │
│                                                           │
│  All services ←→ db (PostgreSQL)                           │
└───────────────────────────────────────────────────────────┘
```

- **No service-to-service calls bypass the network** — every container resolves peers by Docker Compose service name (e.g., `http://agent-client-analyzer:8000`).
- Only **Caddy** exposes ports `80`/`443` externally. The gateway (`agent-authentication`) also exposes `4000` for direct dev access. The QA agent exposes `8003` for webhook callbacks.

### 4.3 Reverse Proxy (Caddy)

The `Caddyfile` defines three server blocks (all with identical routing):

| Domain | Purpose |
|---|---|
| `http://localhost` | Local development |
| `autohub.itbd.dev` | Production (automatic HTTPS via Caddy's ACME) |
| `itbd-autohub.eastus.cloudapp.azure.com` | Legacy Azure DNS — **permanent redirect** to `autohub.itbd.dev` |

**Routing Rules** (evaluated top-to-bottom, first match wins):

| Path Pattern | Target |
|---|---|
| `/qa-health` | `agent-digital-qa:8003` |
| `/api/videos/*` | `agent-digital-qa:8003` |
| `/webhook/*` | `agent-digital-qa:8003` |
| `/api/*` | `agent-authentication:4000` |
| `/*` (everything else) | `ui:3000` |

> **Note:** Webhook and video routes go directly to the QA agent, bypassing the auth gateway. All other `/api/*` calls pass through the authentication gateway.

---

## 5. Database Layer

The platform uses a single **PostgreSQL 15** instance with the database name `agent_rbac`. The schema is initialized by `init_db.sql` and extended by `migrate_schema.sql` and agent-specific migration files.

### 5.1 Core RBAC Schema

#### Tables

| Table | Purpose |
|---|---|
| `roles` | Role definitions (superadmin, admin, manager, user, readonly) with priority levels |
| `permission_categories` | Groupings: agents, integrations, users, configs, audit |
| `permissions` | Fine-grained permissions (e.g., `agents:read`, `users:manage`) with action enum |
| `role_permissions` | Many-to-many mapping of roles → permissions |
| `users` | Full user profile with Azure AD fields, MFA support, session tracking |
| `user_roles` | Many-to-many user → role assignment with optional expiry |
| `user_permission_overrides` | Per-user grant/revoke overrides beyond role baseline |

#### Default Roles

| Role | Priority | Permissions |
|---|---|---|
| **superadmin** | 100 | All permissions (system role, cannot be deleted) |
| **admin** | 80 | All permissions (system role) |
| **manager** | 50 | Read agents, execute agents, read integrations, read/create/update users, read configs, read audit |
| **user** | 10 | Read agents, execute agents, read integrations (system role) |
| **readonly** | 5 | All `read` actions only |

#### Permission Actions Enum

```
create | read | update | delete | execute | export | manage
```

#### User Fields (Azure AD Integration)

| Field | Purpose |
|---|---|
| `azure_oid` | Azure Object ID (immutable, unique) |
| `azure_tenant_id` | Azure Tenant ID |
| `azure_upn` | User Principal Name |
| `azure_groups` | Synced Azure AD group memberships (text array) |
| `sso_provider` | SSO provider identifier (default: `microsoft`) |
| `status` | Enum: `active`, `inactive`, `suspended`, `pending` |
| `token_version` | Bump to invalidate all sessions for a user |

### 5.2 Agent Configuration Tables

| Table | Purpose |
|---|---|
| `agents` | Registry of all agent microservices (name, display_name, status, version, tags) |
| `agent_configs` | Key-value configuration per agent. If `is_secret = TRUE`, the value is encrypted with `pgp_sym_encrypt()` from `pgcrypto` |

### 5.3 Client Analyzer Agent Schema

Extended schema (via `migrate_schema.sql` / `agent-client-analyzer/db/init.sql`):

| Table | Purpose |
|---|---|
| `integration_definitions` | Master catalogue of supported integration platforms |
| `integration_sources` | Links integration definitions to folder paths; flags `can_sync_clients` |
| `integration_tools` | Callable tool functions per integration (maps to `tools.py` functions) with JSON Schema params |
| `clients` | Managed clients synced from external integrations |
| `metric_definitions` | Global metric catalogue (system-seeded + user-extendable) |
| `client_metrics` | Per-client metric tracking with targets and thresholds |
| `client_metric_tool_configs` | Wires a tool to a client metric with runtime parameters and priority |
| `report_runs` | Triggered report executions per client with config snapshots |
| `report_run_results` | Per-metric results with raw payloads and AI-generated narratives |

**Integration Types Supported:** `halopsa`, `connectwise`, `sharepoint`

### 5.4 Digital QA Agent Schema

Managed through migration files in `agent-digital-qa/migrations/`:

| Migration | Tables |
|---|---|
| `001_ticket_qa.sql` | Ticket QA tracking tables |
| `002_ticket_qa_insights.sql` | AI-generated QA insights |

The QA agent runs migrations automatically at startup via its `lifespan` handler calling `init_db()`.

### 5.5 Helper Views & Triggers

**View: `vw_user_effective_permissions`**

Resolves the complete permission set for any user:

```
Effective Permissions = (Role Permissions ∪ Granted Overrides) ∖ Revoked Overrides
```

- Considers role expiry (`expires_at`)
- Considers override expiry
- Sources are tagged as `role` or `override_grant`

**Trigger: `set_updated_at()`**

Automatically maintains `updated_at` timestamps on all major tables before UPDATE.

---

## 6. Authentication & Authorization

### 6.1 Microsoft SSO (Azure AD)

Authentication is handled by the `agent-authentication` service using **Passport.js** with the `passport-microsoft` strategy.

**SSO Flow:**

```
Browser → /api/auth/microsoft
       → Microsoft OAuth2 consent screen
       → Callback: /api/auth/microsoft/callback
       → Passport strategy:
            1. Extract email, Azure OID, display name from profile
            2. Check if user exists in DB (by azure_oid or username)
            3. If new user: INSERT into users table, assign default 'user' role
            4. If existing user: Update last_login_at, increment login_count
            5. Create session user object {id, uuid, username, email, displayName, msalId}
       → Redirect to / (frontend dashboard)
```

**Required Environment Variables:**
- `MICROSOFT_CLIENT_ID` — Azure AD App Registration Client ID
- `MICROSOFT_CLIENT_SECRET` — Azure AD App Registration Secret
- `MICROSOFT_CALLBACK_URL` — OAuth callback URL (e.g., `https://autohub.itbd.dev/api/auth/microsoft/callback`)
- `MICROSOFT_TENANT_ID` — Azure AD Tenant ID

### 6.2 Session Management

- Sessions use `express-session` with server-side storage
- Cookies: `secure: 'auto'`, `sameSite: 'lax'`, `httpOnly: true`
- `trust proxy` is enabled for Caddy reverse proxy compatibility
- Session secret from `SESSION_SECRET` env var

### 6.3 RBAC Model

```
User ──┬── has many ──→ Roles ──── has many ──→ Permissions
       │
       └── has many ──→ Permission Overrides (grant | revoke)
```

**Hierarchy:**
- **Roles** have a `priority` field (higher = more privileged)
- **Permissions** are scoped by `resource` + `action` (e.g., `agents:execute`)
- **Overrides** can explicitly grant or revoke individual permissions per user, with optional expiry dates
- Time-bound roles are supported via `expires_at` on `user_roles`

### 6.4 Permission Resolution

The `getUserAccessProfile()` function (used in both `agent-authentication` and `automation-hub-service`) computes:

```javascript
{
  roles: [...],          // Active roles sorted by priority
  permissions: [...],    // Effective permission names (string array)
  roleNames: [...],      // Shorthand role names
  isSuperadmin: bool,    // Has 'superadmin' role
  canUpdateUsers: bool,  // Has 'users:update' or 'users:manage'
  canManageRoles: bool   // Has 'users:manage'
}
```

This is returned by `/api/auth/me` to the frontend and used for UI-level access control.

---

## 7. API Gateway (agent-authentication)

**Container:** `agent_authentication_service` (Node.js 18 + Express 4)
**Port:** 4000
**Role:** Central API gateway that all `/api/*` traffic passes through.

### 7.1 Auth Routes

Mounted at `/api/auth`:

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/auth/microsoft` | Initiates Microsoft SSO login |
| `GET` | `/api/auth/microsoft/callback` | OAuth2 callback handler |
| `GET` | `/api/auth/logout` | Destroys session, redirects to `/` |
| `GET` | `/api/auth/me` | Returns current authenticated user with full RBAC profile |

### 7.2 Auth Middleware (RBAC Guard)

The `authorizeAndEnrich` middleware runs on all `/api/proxy/*` requests:

1. **Authentication Check:** Extracts username from session (`req.user.username`) or fallback header (`X-User-Name` for dev)
2. **Target Agent Extraction:** Reads `X-Agent-Name` header (required)
3. **Database Validation:** Queries PostgreSQL to verify user exists and is `active`
4. **Header Injection:** Sets `X-User-Name` header with the validated username for downstream agents

If any check fails, the middleware returns `401`, `400`, or `403` with a descriptive error.

### 7.3 Dynamic Reverse Proxy

The `dynamicProxy` middleware (powered by `http-proxy-middleware`) routes requests based on the `X-Agent-Name` header.

**Registered Agent Map:**

| Header Value | Target URL |
|---|---|
| `agent-client-analyzer` | `http://agent-client-analyzer:8000` |
| `agent-digital-qbr` | `http://agent-digital-qbr:8001` |
| `agent-project-manager` | `http://agent-project-manager:8002` |
| `agent-digital-qa` | `http://agent-digital-qa:8003` |
| `automation-hub-service` | `http://automation-hub-service:4001` |

**Path Rewriting:**
- `/api/proxy/data-sources/` → agent receives `/data-sources/`
- The `/api/proxy` prefix is stripped before forwarding

**Error Handling:**
- Unknown agent names → `502 Bad Gateway`
- Unreachable agents → `502 Bad Gateway` with descriptive error

---

## 8. Automation Hub Service (Admin API)

**Container:** `automation_hub_service` (Node.js 18 + Express 5)
**Port:** 4001
**Role:** Administrative CRUD API for managing the platform's users, roles, and agent registrations.

All routes are mounted under `/api/hub` and require the `X-User-Name` header (injected by the gateway).

### 8.1 User Management

**Routes:** `/api/hub/users`

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/` | Any authenticated | List all users with their roles |
| `GET` | `/:id` | Any authenticated | Get single user details |
| `PUT` | `/:id` | `users:update` / `users:manage` | Update status and/or role assignments |

**Role Update Safety:**
- Validates role IDs exist and are active
- Prevents removing the last active superadmin
- Tracks `granted_by` for audit trail

### 8.2 Role & Permission Management

**Routes:** `/api/hub/roles`

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | List all roles ordered by priority |
| `GET` | `/permissions` | List all permissions grouped by category |

### 8.3 Agent Registration & Configuration

**Routes:** `/api/hub/agents`

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/` | Any authenticated | List all registered agents |
| `POST` | `/` | Superadmin only | Register a new agent |
| `PUT` | `/:id` | Superadmin only | Update agent metadata |
| `DELETE` | `/:id` | Superadmin only | Delete an agent and its configs |
| `GET` | `/:id/configs` | Any authenticated | List agent config key-values |
| `POST` | `/:id/configs` | Any authenticated | Add a new config entry |
| `PUT` | `/:id/configs/:configId` | Any authenticated | Update a config entry |
| `DELETE` | `/:id/configs/:configId` | Any authenticated | Delete a config entry |

**Secret Configuration Handling:**
- Config values marked `is_secret: true` are encrypted using `pgp_sym_encrypt()` with the `DB_ENCRYPTION_KEY` environment variable
- Decryption happens at read time via `pgp_sym_decrypt()`
- Non-secret values are stored as plain text

---

## 9. Frontend (UI)

### 9.1 Technology Stack

| Technology | Version | Purpose |
|---|---|---|
| React | 18.3 | Component framework |
| Vite | 5.4 | Build tool & dev server |
| Tailwind CSS | 4.2 | Utility-first styling |
| React Router DOM | 7.13 | Client-side routing |
| Axios | 1.13 | HTTP client |
| Recharts | 3.8 | Data visualization |
| Lucide React | 0.577 | Icon library |
| @dnd-kit | 6.3 / 10.0 | Drag-and-drop interactions |

### 9.2 Application Structure

```
ui/src/
├── main.jsx                        # Entry point
├── App.jsx                         # Root router configuration
├── index.css                       # Global styles
├── app/
│   └── ThemeProvider.jsx            # Dark/light theme context
├── components/
│   ├── ProtectedRoute.jsx           # Auth-guarded route wrapper
│   ├── ModalPortal.jsx              # Portal-based modal rendering
│   └── ui/
│       └── Layout.jsx               # Main app layout (sidebar, nav, content area)
├── contexts/
│   └── AuthContext.jsx              # Global authentication state & SSO session check
├── lib/
│   └── apiClient.js                 # Axios factory for agent-scoped API calls
└── features/
    ├── auth/
    │   └── Login.jsx                # Microsoft SSO login page
    ├── dashboard/
    │   ├── AppsPage.jsx             # Agent grid dashboard (register, edit, launch)
    │   └── AgentSettingsPage.jsx    # Per-agent config key-value management
    ├── settings/
    │   └── SettingsPage.jsx         # User management & role assignment
    ├── agent-client-analyzer/       # Client Analyzer feature module
    │   ├── ClientAnalyzerPage.jsx
    │   ├── routes.jsx
    │   ├── components/
    │   └── pages/
    ├── agent-digital-qbr/           # QBR feature module
    │   ├── routes.jsx
    │   ├── mockData.js
    │   ├── lib/
    │   ├── components/
    │   └── pages/
    ├── agent-digital-qa/            # QA feature module
    │   ├── routes.jsx
    │   └── pages/
    └── agent-project-manager/       # Project Manager feature module
        ├── routes.jsx
        └── pages/
```

### 9.3 Auth Flow (Client-Side)

1. **On App Load:** `AuthContext` calls `GET /api/auth/me`
   - If authenticated → sets `user` state with RBAC profile, stores username in `sessionStorage`
   - If not authenticated → sets `user` to `null`
2. **ProtectedRoute:** Wraps all platform routes. Redirects to `/login` if `user` is null; shows spinner while loading.
3. **Login Page:** Single button → redirects browser to `/api/auth/microsoft` (server-side SSO flow)
4. **Logout:** Calls `/api/auth/logout`, clears `sessionStorage`, browser redirected to `/`

### 9.4 API Client & Proxy Pattern

The `createAgentClient(agentName)` factory creates an Axios instance that:

1. **Prefixes all URLs** with `/api/proxy/` (e.g., `api.get('/tickets')` → `GET /api/proxy/tickets`)
2. **Injects `X-Agent-Name` header** with the specified agent name
3. **Injects `X-User-Name` header** from `sessionStorage`
4. **Handles 401 responses** globally (logs auth expiry)

**Usage in feature modules:**

```javascript
import { createAgentClient } from '@/lib/apiClient';
const api = createAgentClient('agent-client-analyzer');

// This sends: GET /api/proxy/data-sources/ with X-Agent-Name: agent-client-analyzer
const response = await api.get('/data-sources/');
```

**Admin API calls** also use this pattern:

```javascript
const hubClient = createAgentClient('automation-hub-service');
const agents = await hubClient.get('/api/hub/agents');
```

### 9.5 Feature Modules

Each agent has a corresponding feature module in `ui/src/features/`:

| Agent | UI Route | Feature Module |
|---|---|---|
| agent-client-analyzer | `/agents/agent-client-analyzer/*` | `features/agent-client-analyzer/routes.jsx` |
| agent-digital-qbr | `/agents/agent-digital-qbr/*` | `features/agent-digital-qbr/routes.jsx` |
| agent-digital-qa | `/agents/agent-digital-qa/*` | `features/agent-digital-qa/routes.jsx` |
| agent-project-manager | `/agents/agent-project-manager/*` | `features/agent-project-manager/routes.jsx` |

Agents without a dedicated feature module fall back to: `"App Module UI Not Scaffolded Yet"`.

The **Vite dev server** proxies all `/api` calls to `http://agent-authentication:4000` during development.

---

## 10. Agent Microservices

All agent services are Python 3.11 + FastAPI applications served by Uvicorn.

### 10.1 agent-client-analyzer

**Port:** 8000
**Purpose:** Client reporting, integration management, metric tracking, and automated report generation.

**Service Modules:**
| Module | Responsibility |
|---|---|
| `data_sources` | Data source management (CRUD) |
| `configs` | Agent-specific configuration |
| `clients` | Client sync and management |
| `integration_sources` | Integration platform registry |
| `integration_tools` | Tool function registration with JSON Schema |
| `metrics` | Metric definition catalogue |
| `client_metrics` | Per-client metric tracking with thresholds |
| `reports` | Report execution engine |

**Integrations:** HaloPSA, ConnectWise, SharePoint

**Key Dependencies:** FastAPI, SQLAlchemy, psycopg2, OpenAI, Pydantic, jsonschema

**Database:** Uses its own schema (`agent_client_analyzer`) within the shared `agent_rbac` database.

### 10.2 agent-digital-qbr

**Port:** 8001
**Purpose:** Quarterly Business Review (QBR) deck generation and data analysis.

**Route Modules:**
| Module | Responsibility |
|---|---|
| `health_route` | Health check endpoint |
| `teamGPS_route` | Team GPS trend scorecard & CSAT data |
| `haloPSA_route` | HaloPSA ticket data for QBR |
| `sharepoint_route` | SharePoint document access |
| `data_extraction_route` | PDF/document data extraction |

**External Integrations:**
- Team GPS API (trend scorecards, CSAT)
- HaloPSA
- SharePoint
- OpenAI (narrative generation)

**Key Dependencies:** FastAPI, httpx, PyMuPDF, OpenAI, pandas, python-pptx, matplotlib

### 10.3 agent-digital-qa

**Port:** 8003
**Purpose:** Service call quality assurance, AI-powered auditing, video indexing, and dashboard analytics.

**Route Modules:**
| Module | Responsibility |
|---|---|
| `health_route` | Health check |
| `dashboard_route` | QA dashboard analytics |
| `audit_route` | Single ticket AI audit |
| `batch_audit_route` | Batch AI auditing |
| `boards_route` | Kanban/board views |
| `agents_route` | Agent performance tracking |
| `parameters_route` | QA parameter management |
| `thresholds_route` | Score threshold configuration |
| `video_indexer_route` | Azure Video Indexer integration |
| `calendar_route` | Calendar event fetching |
| `webhook_route` | External webhook receiver |

**Key Dependencies:** FastAPI, OpenAI, httpx, azure-storage-blob, psycopg2

**Notable:** This is the only agent with **direct Caddy routes** (bypassing auth) for webhooks and video endpoints. It also runs its own DB migrations on startup.

### 10.4 agent-project-manager

**Port:** 8002
**Purpose:** Project tracking and management.

**Route Modules:**
| Module | Responsibility |
|---|---|
| `health_route` | Health check |
| `projects_route` | Project CRUD and tracking |

**Key Dependencies:** FastAPI, httpx, python-dotenv

---

## 11. New Agent App Enrollment (Complete Guide)

This section provides a complete, step-by-step guide for adding a new agent microservice to the Automation Hub platform.

### 11.1 Step 1 — Create the Agent Service

Create a new directory at the repository root:

```
agent-my-new-agent/
├── main.py              # (or server.js for Node.js agents)
├── requirements.txt     # (or package.json)
├── Dockerfile
├── .env                 # Environment variables (gitignored)
└── routes/
    ├── __init__.py
    └── health_route.py
```

**Minimum FastAPI Example (`main.py`):**

```python
from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="My New Agent", version="1.0.0")

@app.get("/")
def root():
    return {"message": "My New Agent is running"}

@app.get("/health")
def health():
    return {"status": "OK"}

@app.get("/data")
def get_data(x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Missing X-User-Name header")
    return {"data": "...", "user": x_user_name}
```

> **Important:** The gateway injects `X-User-Name` into all proxied requests. Your agent can read this header to identify the authenticated user.

### 11.2 Step 2 — Containerize with Docker

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8004"]
```

> Choose an unused port. See [Port Allocation Map](#14-port-allocation-map) for current assignments.

### 11.3 Step 3 — Register in docker-compose.yml

Add the service to `docker-compose.yml`:

```yaml
agent-my-new-agent:
  build:
    context: ./agent-my-new-agent
    dockerfile: Dockerfile
  container_name: agent_my_new_agent_service
  env_file:
    - ./agent-my-new-agent/.env      # Optional
  environment:
    - DB_HOST=db                      # If DB access needed
    - DB_PORT=5432
    - DB_USER=admin
    - DB_PASSWORD=password
    - DB_NAME=agent_rbac
  networks:
    - agent-net
  depends_on:
    db:
      condition: service_healthy      # If DB access needed
```

**Key rules:**
- The `service name` (e.g., `agent-my-new-agent`) becomes the Docker DNS hostname
- Attach to the `agent-net` network
- Use `depends_on` with health check if the agent queries the database

### 11.4 Step 4 — Register in the Proxy Middleware

Edit `agent-authentication/middlewares/proxyMiddleware.js` and add your agent to the `REGISTERED_AGENTS` map:

```javascript
const REGISTERED_AGENTS = {
    'agent-client-analyzer': 'http://agent-client-analyzer:8000',
    'agent-digital-qbr': 'http://agent-digital-qbr:8001',
    'agent-project-manager': 'http://agent-project-manager:8002',
    'agent-digital-qa': 'http://agent-digital-qa:8003',
    'automation-hub-service': 'http://automation-hub-service:4001',
    // ↓ ADD YOUR AGENT HERE ↓
    'agent-my-new-agent': 'http://agent-my-new-agent:8004',
};
```

> **The key must exactly match the Docker Compose service name.** This is how the `X-Agent-Name` header is resolved to an internal URL.

### 11.5 Step 5 — Add Frontend Feature Module

Create the UI feature module:

```
ui/src/features/agent-my-new-agent/
├── routes.jsx           # Route definitions
└── pages/
    └── HomePage.jsx     # Main page component
```

**`routes.jsx`:**

```jsx
import { Routes, Route } from 'react-router-dom';
import HomePage from './pages/HomePage';

export default function MyNewAgentRoutes() {
  return (
    <Routes>
      <Route index element={<HomePage />} />
    </Routes>
  );
}
```

**`pages/HomePage.jsx`:**

```jsx
import { createAgentClient } from '@/lib/apiClient';
const api = createAgentClient('agent-my-new-agent');

export default function HomePage() {
  // Use api.get(), api.post(), etc. — all automatically routed through the proxy
  return <div>My New Agent</div>;
}
```

**Register the route in `App.jsx`:**

```jsx
import MyNewAgentRoutes from './features/agent-my-new-agent/routes';

// Inside the <Route path="/" ...> block:
<Route path="agents/agent-my-new-agent/*" element={<MyNewAgentRoutes />} />
```

### 11.6 Step 6 — Register the Agent via the UI

Once all containers are running:

1. Open the Automation Hub dashboard at `https://autohub.itbd.dev`
2. Log in with Microsoft SSO (must have **superadmin** role)
3. Navigate to the **Registered Agents** page (home dashboard)
4. Click **"Register New Agent"**
5. Fill in the registration form:

| Field | Value | Notes |
|---|---|---|
| **Agent Configuration Key Name** | `agent-my-new-agent` | **Must** exactly match the Docker Compose service name and proxy key |
| **Display Name** | `My New Agent` | Human-readable name shown in the dashboard |
| **Description** | `Describe what the agent does` | Shown on the agent card |
| **Tags** | `AI, Reporting, Beta` | Comma-separated, used for filtering |
| **Status** | `In Development` or `Active` | Controls status indicator on card |

6. Click **"Register Agent"**

The agent now appears as a card on the dashboard and can be launched by clicking "Open App".

### 11.7 Step 7 — Configure Agent Settings

After registration, you can store encrypted configuration values:

1. Navigate to the agent's **Settings** page (gear icon on agent card, or `/agents/agent-my-new-agent/settings`)
2. Click **"Add Setting"**
3. Fill in:
   - **Config Key:** e.g., `OPENAI_API_KEY`
   - **Config Value:** The actual value
   - **Description:** What this config is for
   - **Is Secret:** Toggle ON for encrypted storage
4. Click **Save**

These configs are stored in the `agent_configs` table and can be queried by the agent at runtime via the admin API.

### 11.8 Enrollment Checklist

```
□ Agent service code created (main.py / server.js)
□ Dockerfile created and builds successfully
□ Service added to docker-compose.yml on agent-net network
□ Agent added to REGISTERED_AGENTS in proxyMiddleware.js
□ Frontend feature module created (routes.jsx + pages)
□ Route registered in ui/src/App.jsx
□ Agent registered in the UI dashboard (superadmin required)
□ Agent settings/configs added via the UI settings page
□ Health check endpoint implemented (GET /health)
□ Agent reads X-User-Name header for user identity
```

---

## 12. Request Lifecycle (End-to-End)

A complete request from the user's browser to an agent and back:

```
1.  Browser: GET https://autohub.itbd.dev/agents/agent-client-analyzer
    ↓
2.  Caddy: Path matches /* → reverse_proxy ui:3000
    ↓
3.  UI (React): React Router renders <ClientAnalyzerRoutes />
    Component calls: api.get('/data-sources/')
    ↓
4.  Axios Interceptor: Prepends /api/proxy → GET /api/proxy/data-sources/
    Injects headers: X-Agent-Name: agent-client-analyzer, X-User-Name: user@company.com
    ↓
5.  Caddy: Path matches /api/* → reverse_proxy agent-authentication:4000
    ↓
6.  agent-authentication:
    a. Route match: /api/proxy/* → authorizeAndEnrich middleware
    b. Extract username from session (or X-User-Name header in dev)
    c. Extract X-Agent-Name header → "agent-client-analyzer"
    d. Query PostgreSQL: Validate user exists and status = 'active'
    e. Inject validated X-User-Name into request headers
    f. Pass to dynamicProxy middleware
    ↓
7.  dynamicProxy:
    a. Read X-Agent-Name → lookup REGISTERED_AGENTS map
    b. Resolve target: http://agent-client-analyzer:8000
    c. Strip /api/proxy prefix → forward as GET /data-sources/
    ↓
8.  agent-client-analyzer:8000:
    a. FastAPI receives GET /data-sources/
    b. Reads X-User-Name header for user context
    c. Executes business logic, queries database
    d. Returns JSON response
    ↓
9.  Response flows back: agent → proxy → auth gateway → Caddy → Browser
```

---

## 13. Environment Variables Reference

### agent-authentication (`.env`)

| Variable | Description |
|---|---|
| `MICROSOFT_CLIENT_ID` | Azure AD App Registration Client ID |
| `MICROSOFT_CLIENT_SECRET` | Azure AD App Registration Secret |
| `MICROSOFT_CALLBACK_URL` | OAuth2 callback URL |
| `MICROSOFT_TENANT_ID` | Azure AD Tenant ID |
| `SESSION_SECRET` | Express session signing secret |
| `DB_HOST` | PostgreSQL host (default: `db`) |
| `DB_PORT` | PostgreSQL port (default: `5432`) |
| `DB_USER` | PostgreSQL user (default: `admin`) |
| `DB_PASSWORD` | PostgreSQL password |
| `DB_NAME` | Database name (default: `agent_rbac`) |
| `PORT` | Server port (default: `4000`) |

### automation-hub-service

| Variable | Description |
|---|---|
| `PORT` | Server port (default: `4001`) |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | PostgreSQL connection |
| `DB_ENCRYPTION_KEY` | Symmetric key for `pgp_sym_encrypt()` / `pgp_sym_decrypt()` |

### agent-digital-qbr

| Variable | Description |
|---|---|
| `API_URL` | Team GPS trend scorecard API URL |
| `CSAT_API_URL` | Team GPS CSAT API URL |
| `API_KEY` | Team GPS API key |
| `TEAM_GPS_CACHE_TTL_SECONDS` | Cache TTL in seconds (default: `300`) |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | PostgreSQL connection |

### agent-digital-qa (`.env`)

| Variable | Description |
|---|---|
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | PostgreSQL connection |
| (Additional) | OpenAI API key, Azure Storage connection, Video Indexer credentials |

### agent-client-analyzer (`.env`)

| Variable | Description |
|---|---|
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | PostgreSQL connection |
| (Additional) | OpenAI API key, integration-specific credentials |

### PostgreSQL (db)

| Variable | Description |
|---|---|
| `POSTGRES_USER` | `admin` |
| `POSTGRES_PASSWORD` | `password` |
| `POSTGRES_DB` | `agent_rbac` |

---

## 14. Port Allocation Map

| Port | Service | Protocol |
|---|---|---|
| **80** | Caddy (HTTP) | HTTP |
| **443** | Caddy (HTTPS) | HTTPS |
| **3000** | UI (Vite dev server) | HTTP (internal) |
| **4000** | agent-authentication (API Gateway) | HTTP |
| **4001** | automation-hub-service (Admin API) | HTTP |
| **5432** | PostgreSQL | TCP |
| **8000** | agent-client-analyzer | HTTP |
| **8001** | agent-digital-qbr | HTTP |
| **8002** | agent-project-manager | HTTP |
| **8003** | agent-digital-qa | HTTP |
| **8004+** | *(Available for new agents)* | — |

---

## 15. Technology Stack Summary

### Backend

| Layer | Technology |
|---|---|
| API Gateway | Node.js 18, Express 4, Passport.js, http-proxy-middleware |
| Admin API | Node.js 18, Express 5 |
| Agent Services | Python 3.11, FastAPI, Uvicorn |
| Database | PostgreSQL 15 with pgcrypto, uuid-ossp extensions |
| Authentication | Microsoft OAuth2 (Azure AD) via passport-microsoft |
| Reverse Proxy | Caddy 2 (Alpine) |
| Containerization | Docker, Docker Compose 3.8 |

### Frontend

| Layer | Technology |
|---|---|
| Framework | React 18 |
| Build Tool | Vite 5 |
| Styling | Tailwind CSS 4 |
| HTTP Client | Axios |
| Routing | React Router DOM 7 |
| Charts | Recharts 3 |
| Icons | Lucide React |
| Drag & Drop | @dnd-kit |

---

## 16. Deployment & Domain Configuration

### Domains

| Domain | Purpose |
|---|---|
| `autohub.itbd.dev` | Primary production domain (Caddy auto-HTTPS) |
| `itbd-autohub.eastus.cloudapp.azure.com` | Azure VM DNS — redirects permanently to primary domain |
| `http://localhost` | Local development |

### Deployment Steps

1. SSH into the Azure VM
2. `cd /path/to/automation-hub`
3. `docker compose pull` (if using remote images)
4. `docker compose up -d --build`
5. Caddy automatically provisions and renews TLS certificates for `autohub.itbd.dev`

### Allowed Hosts (Vite Dev)

The Vite dev server is configured to accept connections from:
- `itbd-autohub.eastus.cloudapp.azure.com`
- `autohub.itbd.dev`

---

## 17. Security Considerations

| Area | Implementation |
|---|---|
| **Authentication** | Microsoft SSO via Azure AD (OAuth2). No local password login for SSO users. |
| **Session Security** | HTTP-only, SameSite=Lax, Secure (auto) cookies. Server-side session store. |
| **RBAC** | Five-tier role hierarchy with fine-grained permissions and per-user overrides. |
| **Secret Storage** | Agent config secrets encrypted at rest via PostgreSQL `pgcrypto` (`pgp_sym_encrypt`). |
| **Proxy Security** | All API traffic passes through auth gateway RBAC guard (except webhooks). |
| **Network Isolation** | All containers on internal bridge network. Only Caddy and specific debug ports exposed. |
| **Trust Proxy** | Express `trust proxy` enabled for correct client IP resolution behind Caddy. |
| **Superadmin Protection** | Cannot remove the last active superadmin role. System roles cannot be deleted. |
| **Token Versioning** | `token_version` field on users allows invalidating all sessions by incrementing. |
| **Account Lockout** | `failed_login_count` and `locked_until` fields support account lockout policies. |

---

## 18. Appendix — Entity Relationship Diagram (Text)

```
┌──────────────────┐       ┌──────────────────┐       ┌──────────────────────┐
│     roles        │       │   permissions    │       │ permission_categories│
│──────────────────│       │──────────────────│       │──────────────────────│
│ id (PK)          │       │ id (PK)          │       │ id (PK)              │
│ name (UNIQUE)    │       │ name (UNIQUE)    │       │ name (UNIQUE)        │
│ display_name     │       │ action (ENUM)    │       │ description          │
│ priority         │       │ resource         │       └──────────┬───────────┘
│ is_system        │       │ category_id (FK) │────────────────→ │
│ is_active        │       └────────┬─────────┘
└────────┬─────────┘                │
         │                          │
         │    ┌─────────────────────┤
         │    │ role_permissions    │
         │    │─────────────────────│
         └───→│ role_id (FK)       │
              │ permission_id (FK) │←──────────────────────────────┘
              │ granted_by         │
              └────────────────────┘

┌───────────────────────┐
│       users           │
│───────────────────────│
│ id (PK)               │
│ uuid (UNIQUE)         │
│ username (UNIQUE)     │
│ email (UNIQUE)        │
│ azure_oid (UNIQUE)    │
│ azure_tenant_id       │
│ status (ENUM)         │
│ ...                   │
└────────┬──────────────┘
         │
         │    ┌──────────────────────┐
         │    │ user_roles           │
         └───→│ user_id (FK)        │
              │ role_id (FK)        │←──→ roles
              │ granted_by (FK)     │
              │ expires_at          │
              └──────────────────────┘
         │
         │    ┌─────────────────────────────┐
         └───→│ user_permission_overrides   │
              │ user_id (FK)                │
              │ permission_id (FK)          │←──→ permissions
              │ override_type (grant|revoke)│
              │ expires_at                  │
              └─────────────────────────────┘

┌──────────────────┐       ┌──────────────────┐
│     agents       │       │  agent_configs   │
│──────────────────│       │──────────────────│
│ id (PK)          │       │ id (PK)          │
│ uuid (UNIQUE)    │       │ agent_id (FK)    │←──┐
│ name (UNIQUE)    │       │ config_key       │   │
│ display_name     │       │ config_value     │   │
│ status           │       │ is_secret        │   │
│ version          │       │ description      │   │
│ tags[]           │       └──────────────────┘   │
│ created_by (FK)  │──────────────────────────────┘
└──────────────────┘
```

---

*This document is auto-generated from source code analysis and should be kept in sync with the codebase. For the latest README quick-start, see `README.md`.*
