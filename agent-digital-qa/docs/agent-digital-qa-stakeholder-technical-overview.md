# Agent Digital QA: Stakeholder Technical Overview

Snapshot date: March 26, 2026.

Audience: service leaders, operations stakeholders, QA managers, and engineering partners.

Purpose: explain what Agent Digital QA does today, how data moves through the service, and how a vectorization layer can extend the platform.

## Executive Summary

Agent Digital QA is a FastAPI-based service that audits MSP support tickets and exposes the results through a React dashboard. It scores ticket quality, summarizes findings, groups results by board and technician, and allows QA parameter maintenance from the UI.

The current implementation is best described as a pilot or early production foundation. It is operational and understandable, but its persistence layer is file-based, its reporting depends on local JSON snapshots, and semantic retrieval or vector search is not implemented yet.

The next meaningful evolution is to unify the audit engine, move persistence into the existing PostgreSQL footprint, and add data vectorization so the platform can retrieve similar tickets, recommend knowledge articles, detect recurring issue clusters, and improve audit consistency over time.

## What The Agent Delivers

- Quality scoring for individual support tickets.
- Narrative audit summaries and parameter-level notes.
- Team or board-level scorecards for operational review.
- Technician-level visibility for coaching and performance management.
- Editable QA weighting for superadmin users.
- Seed or backfill support using historical ticket files.

## Current-State Architecture

Agent Digital QA runs as its own container in the `automation-hub` Docker Compose stack. The browser reaches the application through Caddy. UI traffic is served by the React container, and API traffic under `/api/*` is forwarded to the authentication service, which dynamically proxies the request to the `agent-digital-qa` backend based on the `X-Agent-Name` header.

Inside the backend, FastAPI routes load ticket, agent, audit, and parameter files from the local `data` folder. The batch audit path sends ticket content to OpenAI for AI scoring, while dashboard and board routes read the stored audit results and return aggregated views to the UI.

## Diagram 1: Current-State System Context

```text
[Browser User]
      |
      v
[Caddy reverse proxy]
      |
      +--> [UI container: React Digital QA pages]
      |
      +--> /api/* -> [agent-authentication]
                       |
                       v
                [dynamic proxy middleware]
                       |
                       v
                [agent-digital-qa FastAPI]
                   |        |         |
                   |        |         +--> [OpenAI chat completion]
                   |        |
                   |        +--> [ticket.json]
                   |        +--> [quality_parameters.json]
                   |        +--> [agents.json]
                   |
                   +--> [audits.json]
```

## Core Components

- React UI pages for dashboard, audit list, audit detail, board views, manual ticket audit, and parameter editing.
- FastAPI application entry point with route modules for `health`, `dashboard`, `audits`, `batch-audit`, `boards`, `agents`, and `parameters`.
- Local storage services that read and write `audits.json`.
- Agent lookup service that caches `agents.json` in memory for faster name resolution.
- AI batch audit service that calls OpenAI once per ticket and computes weighted totals and grades.
- Upstream authentication and routing service that enforces the agent proxy boundary.

## Main Workflows

### Manual Ticket Audit Flow

The user opens the ticket audit form in the UI and submits ticket details such as title, description, resolution, response time, technician, rating, and notes. The backend scores the ticket with deterministic rules and appends the result to `audits.json`.

This path is useful for ad hoc reviews and demonstrations, but it uses a smaller five-parameter scoring model than the AI batch path.

### Batch AI Audit Flow

The batch route loads the first `N` tickets from `ticket.json`, extracts a defined set of ticket fields, loads the ten-parameter QA model from `quality_parameters.json`, and builds a prompt for OpenAI. Each ticket is audited independently, graded, and immediately persisted so partial progress is not lost if a later request fails.

This path powers the seeded audit corpus and aligns more closely with the stakeholder-facing QA model because it evaluates ten weighted parameters, including SLA, categorization, assignment quality, documentation quality, KB linkage, tagging, and strategic opportunity capture.

### Dashboard And Board Reporting Flow

Dashboard and board endpoints load all audits from `audits.json`, compute portfolio metrics such as average percentage and grade distribution, resolve technician names using `agents.json`, and return aggregate views for the React UI.

## Diagram 2: Current-State Audit Data Flow

```text
[ticket.json] ---> [field extraction] ---> [prompt assembly]
                                           |
                                           v
                                  [OpenAI AI audit]
                                           |
                                           v
                        [weighted scoring and grade calculation]
                                           |
                                           v
                                      [audits.json]
                                           |
                     +---------------------+--------------------+
                     |                                          |
                     v                                          v
               [/dashboard]                               [/boards]
                     |                                          |
                     v                                          v
              [QA dashboard UI]                         [Board detail UI]
```

## Current Repository Data Footprint

The repository snapshot dated March 26, 2026 contains the following QA data set:

- 50 source tickets in `ticket.json`.
- 50 saved audits in `audits.json`.
- 242 agent records in `agents.json`.
- 10 weighted QA parameters in `quality_parameters.json`.
- 4 observed teams or boards in the sample set: `Backups`, `MSP Business Helpdesk`, `NOC RMM Critical`, and `NOC RMM Urgent`.

The saved audit sample averages 54.4 percent across the seeded corpus, with most results falling into `Fair`, `Poor`, or `Critical` bands. This suggests the platform already has enough variation to support coaching, trend analysis, and semantic clustering once the storage model is upgraded.

## Data Model Summary

The primary source record is the support ticket. Relevant fields include ticket identity, client, board or team, agent ownership, categories, priority, SLA dates, KB linkage, ticket tags, and the raw ticket details text.

The primary output record is the audit result. Audit records contain audit identity, ticket identity, team, agent reference, audit timestamp, narrative summary, recommendations in the seeded sample, parameter-level scores and notes, total score, percentage, and grade.

The ten-parameter QA model is stored separately and defines the scoring criteria, maximum weights, special-case handling, and grade interpretation logic used for AI auditing.

## API Surface

```text
GET  /health                 Service health check
GET  /dashboard              Portfolio summary metrics and recent audits
GET  /audits                 All saved audits
GET  /audits/{audit_id}      One audit detail record
POST /audits/ticket          Manual rule-based ticket audit
GET  /audits/parameters      Five-parameter manual audit definition
POST /batch-audit            AI batch audit of up to 50 tickets
GET  /boards                 Team or board aggregates
GET  /boards/{board_name}    Engineer breakdown for a board
GET  /agents                 Active agent list
GET  /agents/{agent_id}      Agent detail
GET  /parameters             Ten-parameter AI audit configuration
PUT  /parameters             Update ten-parameter AI audit configuration
```

## Security And Operational Boundaries

Authentication and request routing are handled upstream from the QA service. The frontend injects `X-Agent-Name`, and the authentication service uses that header to proxy requests to the correct backend agent container.

The QA service itself does not implement local RBAC logic. In practice, that means the service trusts upstream enforcement. This is acceptable for an internal prototype, but production hardening should add service-side authorization checks for sensitive endpoints such as parameter updates.

The AI batch flow sends ticket content to OpenAI. Ticket samples include names, phone numbers, and operational detail, so data governance and redaction policy should be treated as a first-class design concern before wider rollout or vectorization.

Although the broader stack includes PostgreSQL, this agent currently does not store QA data in the database. It depends on local JSON files instead, which limits concurrency, lineage control, and analytical scalability.

## Data Vectorization: Recommended Next-State Design

Data vectorization is not implemented in the current codebase. The design below is the recommended next step for semantic retrieval, recurring issue analysis, and context-aware AI auditing.

In this context, vectorization means converting ticket, audit, and knowledge content into dense numerical embeddings so semantically similar records can be retrieved even when wording differs. That allows the QA platform to move from simple scoring and aggregation into pattern recognition and retrieval-augmented analysis.

## Diagram 3: Proposed Vectorization Pipeline

```text
[Tickets] [Audit notes] [KB articles] [Technician comments]
      \         |              |                 /
       \        |              |                /
        +--> [normalize and redact sensitive text]
                          |
                          v
                [chunk records and attach metadata]
                          |
                          v
                   [embedding generation]
                          |
                          v
              [vector index + metadata store layer]
                 |          |           |         |
                 v          v           v         v
        [similar ticket] [KB lookup] [trend] [coaching insights]
          retrieval      retrieval   analysis   and guidance
```

## Recommended Vectorization Scope

- Ticket semantic text: summary, details, category path, team, priority, and any technician-authored updates.
- Audit semantic text: audit summary, recommendations, and parameter notes.
- Knowledge content: KB title, symptoms, root cause, and resolution steps.
- Board and trend signals: repeated low-score patterns, repeated alert families, and recurring asset issues.

## Recommended Vector Metadata

- `record_type`: ticket, audit, kb_article, or technician_note.
- `source_id`: ticket ID, audit ID, or KB ID.
- `client_name`, `team`, `agent_id`, and `technician`.
- `category_1` through `category_4`, `priority_id`, and `matched_kb_id`.
- `ticket_tags`, `grade`, `percentage`, and `audited_at`.
- `embedding_version`, `text_hash`, and `ingested_at` for lifecycle control.

## Recommended Vectorization Workflow

- Normalize inbound text and redact or mask direct identifiers where policy requires it.
- Chunk long tickets and KB articles into retrieval-friendly segments while keeping ticket-level metadata attached.
- Generate embeddings for each chunk and upsert them into a vector-capable store.
- Retrieve similar tickets and KB entries during audit execution to provide comparable history and proven resolutions.
- Use metadata filters to narrow retrieval by board, client, category, priority, or grade.
- Feed retrieved context into the AI audit step so scoring and recommendations are grounded in prior examples.

## Recommended Storage Approach

The most pragmatic first implementation is to extend the existing PostgreSQL footprint with a vector extension such as `pgvector`, then move audit and ticket persistence out of local JSON files and into relational tables with vector columns or companion vector tables.

This approach keeps the operational surface area small, aligns with the existing stack, and gives the team a clear migration path from local file storage to searchable historical memory. A managed vector database can be considered later if corpus size, latency targets, or multi-tenant isolation requirements outgrow the PostgreSQL approach.

## Stakeholder Value Of Vectorization

- Faster auditing because similar historical tickets and prior QA notes can be retrieved automatically.
- Better KB adoption because the system can suggest related articles when `matched_kb_id` is empty.
- Better service leadership insight because recurring low-score clusters become visible by board, client, or issue family.
- Better technician coaching because the platform can compare a weak ticket against stronger historical examples.
- Better strategic visibility because repeated patterns can expose larger service gaps and upsell opportunities.

## Key Constraints And Risks In The Current Implementation

- Two audit engines exist today: a five-parameter manual scorer and a ten-parameter AI scorer.
- The seeded audit sample includes recommendations, but the current runtime AI batch path persists a slightly different structure.
- Audit persistence is file-based, so concurrent writes and audit lineage are not robust.
- The agent depends on upstream auth and does not enforce its own authorization rules.
- No queue, retry orchestration, or long-running job framework exists for larger audit batches.
- Vectorization and semantic retrieval are currently absent, so the platform cannot reuse historical context intelligently.

## Recommended Roadmap

- Phase 1: unify the audit schema and scoring engine so manual and AI flows produce one consistent output model.
- Phase 2: move tickets, audits, and parameters into PostgreSQL and add proper audit lineage and permissions.
- Phase 3: add vectorization for tickets, audits, and KB content with metadata-aware semantic retrieval.
- Phase 4: use retrieved context inside the AI audit flow and expose recurring-pattern analytics in the UI.
- Phase 5: add background job handling, observability, and production controls for scale.

## Closing Position

Agent Digital QA already demonstrates the core workflow stakeholders care about: score the quality of service tickets, summarize what happened, and surface the results by team and technician. Its next step is not a redesign of the user journey, but a strengthening of the data layer.

A database-backed architecture with vectorization will turn the current point-in-time QA tool into a reusable operational memory system that supports audit consistency, knowledge reuse, coaching, and portfolio-level service improvement.
