-- ============================================================
-- CLIENT ANALYZER AGENT - DATABASE MIGRATION v3
-- ============================================================
-- Existing tables and their PK types (DO NOT REDEFINE):
--   agent_integrations       id INTEGER
--   audit_logs               id BIGINT
--   integration_credentials  id INTEGER
--   integration_definitions  id INTEGER
--
-- New tables:
--   integration_sources
--   integration_tools
--   clients
--   metric_definitions
--   client_metrics
--   client_metric_tool_configs
--   report_runs
--   report_run_results
-- ============================================================


-- ------------------------------------------------------------
-- ENUMS
-- ------------------------------------------------------------
CREATE TYPE report_run_status AS ENUM (
    'pending', 'running', 'completed', 'failed', 'cancelled'
);

CREATE TYPE result_status AS ENUM (
    'ok', 'warning', 'critical', 'no_data', 'error'
);


-- ============================================================
-- 1. INTEGRATION_SOURCES
--    Global registry of integration types.
--    Linked to integration_definitions (id INTEGER) which
--    already holds the canonical integration catalogue.
--    Adds the extra fields needed by this agent:
--      - integration_path  → folder inside /integrations/
--      - can_sync_clients  → whether clients can be imported from it
-- ============================================================
CREATE TABLE integration_sources (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    -- FK to existing integration_definitions table (INTEGER PK)
    integration_definition_id INTEGER   NOT NULL
                                REFERENCES integration_definitions (id) ON DELETE RESTRICT,
    -- Folder path relative to project root e.g. "integrations/halopsa"
    integration_path        VARCHAR(500) NOT NULL,
    can_sync_clients        BOOLEAN     NOT NULL DEFAULT FALSE,
    is_active               BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_integration_source_definition UNIQUE (integration_definition_id)
);

CREATE INDEX idx_integration_sources_definition ON integration_sources (integration_definition_id);


-- ============================================================
-- 2. INTEGRATION_TOOLS
--    All callable tools registered per integration source.
--    Each row maps 1:1 to a function inside that
--    integration's tools.py file.
--    params_schema (JSON Schema) describes the function's
--    accepted parameters — drives the UI form and runtime
--    validation.
-- ============================================================
CREATE TABLE integration_tools (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    integration_source_id   UUID        NOT NULL
                                REFERENCES integration_sources (id) ON DELETE CASCADE,
    -- Exact function name in tools.py e.g. "get_open_tickets"
    function_name           VARCHAR(255) NOT NULL,
    display_name            VARCHAR(255) NOT NULL,
    description             TEXT,
    -- JSON Schema for the function's parameters
    params_schema           JSONB       NOT NULL DEFAULT '{}',
    is_active               BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_tool_per_integration UNIQUE (integration_source_id, function_name)
);

CREATE INDEX idx_integration_tools_source ON integration_tools (integration_source_id);


-- ============================================================
-- 3. CLIENTS
--    Managed clients synced from an external integration.
--
--    source_agent_integration_id  → the live agent_integrations
--                                   instance used for syncing
--                                   (INTEGER FK)
--    source_client_id             → the client's ID inside the
--                                   external system
-- ============================================================
CREATE TABLE clients (
    id                              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name                            VARCHAR(255) NOT NULL,
    slug                            VARCHAR(100) NOT NULL UNIQUE,
    -- Which integration source type this client came from
    integration_source_id           UUID        NOT NULL
                                        REFERENCES integration_sources (id) ON DELETE RESTRICT,
    -- The live integration instance used to sync this client
    -- FK to existing agent_integrations (id INTEGER)
    source_agent_integration_id     INTEGER     NOT NULL
                                        REFERENCES agent_integrations (id) ON DELETE RESTRICT,
    -- The client's ID in the external system (e.g. HaloPSA client ID)
    source_client_id                VARCHAR(255) NOT NULL,
    last_synced_at                  TIMESTAMPTZ,
    is_active                       BOOLEAN     NOT NULL DEFAULT TRUE,
    -- Raw fields pulled from the source system
    source_metadata                 JSONB       NOT NULL DEFAULT '{}',
    created_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- A client ID is unique per integration instance
    CONSTRAINT uq_client_per_source UNIQUE (source_agent_integration_id, source_client_id)
);

CREATE INDEX idx_clients_slug                   ON clients (slug);
CREATE INDEX idx_clients_integration_source     ON clients (integration_source_id);
CREATE INDEX idx_clients_agent_integration      ON clients (source_agent_integration_id);


-- ============================================================
-- 4. METRIC_DEFINITIONS
--    Global catalogue of metrics — system-seeded and
--    user-extendable. Completely decoupled from tools;
--    tools are wired at the client_metric level.
-- ============================================================
CREATE TABLE metric_definitions (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(255) NOT NULL UNIQUE,
    slug        VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    unit        VARCHAR(50),                -- "%", "count", "hours", "score" …
    is_system   BOOLEAN     NOT NULL DEFAULT FALSE,
    is_active   BOOLEAN     NOT NULL DEFAULT TRUE,
    -- INTEGER FK to match existing user table convention (adjust if users table differs)
    created_by  INTEGER,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_metric_definitions_slug ON metric_definitions (slug);

-- ============================================================
-- 5. CLIENT_METRICS
--    Which metrics are tracked for a client, with
--    per-client targets and thresholds.
--    No tools here — tools live in client_metric_tool_configs.
-- ============================================================
CREATE TABLE client_metrics (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id               UUID        NOT NULL REFERENCES clients (id) ON DELETE CASCADE,
    metric_definition_id    UUID        NOT NULL REFERENCES metric_definitions (id) ON DELETE RESTRICT,
    is_enabled              BOOLEAN     NOT NULL DEFAULT TRUE,
    target_value            NUMERIC(12,4),
    warning_threshold       NUMERIC(12,4),
    critical_threshold      NUMERIC(12,4),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_client_metric UNIQUE (client_id, metric_definition_id)
);

CREATE INDEX idx_client_metrics_client_id ON client_metrics (client_id);
CREATE INDEX idx_client_metrics_metric_id ON client_metrics (metric_definition_id);


-- ============================================================
-- 6. CLIENT_METRIC_TOOL_CONFIGS
--    Wires a tool to a client metric with concrete runtime
--    parameters.
--
--    User flow:
--      1. Pick an agent_integration instance (INTEGER FK)
--         → implies which integration_source (and tools) apply
--      2. Pick an integration_tool from that source
--      3. Fill tool_params (validated against params_schema)
--
--    At runtime the agent:
--      - Reads function_name from integration_tools
--      - Calls integrations/<slug>/tools.py → function(**tool_params)
--
--    Multiple tool configs per client_metric are supported;
--    priority (ASC) controls execution order / fallback.
-- ============================================================
CREATE TABLE client_metric_tool_configs (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    client_metric_id        UUID        NOT NULL
                                REFERENCES client_metrics (id) ON DELETE CASCADE,
    -- Live integration instance to call (INTEGER FK)
    agent_integration_id    INTEGER     NOT NULL
                                REFERENCES agent_integrations (id) ON DELETE RESTRICT,
    -- The specific tool to invoke
    integration_tool_id     UUID        NOT NULL
                                REFERENCES integration_tools (id) ON DELETE RESTRICT,
    -- Runtime params passed directly into the tool function
    tool_params             JSONB       NOT NULL DEFAULT '{}',
    -- Lower = higher priority when multiple tools exist for the same metric
    priority                SMALLINT    NOT NULL DEFAULT 1,
    is_enabled              BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_cmtc_client_metric_id      ON client_metric_tool_configs (client_metric_id);
CREATE INDEX idx_cmtc_agent_integration_id  ON client_metric_tool_configs (agent_integration_id);
CREATE INDEX idx_cmtc_integration_tool_id   ON client_metric_tool_configs (integration_tool_id);


-- ============================================================
-- 7. REPORT_RUNS
--    Each triggered report for a client.
--    config_snapshot captures the full wiring at run time
--    so historical reports remain reproducible even if
--    configs change later.
-- ============================================================
CREATE TABLE report_runs (
    id              UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id       UUID                NOT NULL REFERENCES clients (id) ON DELETE CASCADE,
    -- INTEGER FK — matches existing user table convention
    triggered_by    INTEGER,
    status          report_run_status   NOT NULL DEFAULT 'pending',
    started_at      TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,
    error_message   TEXT,
    config_snapshot JSONB               NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ         NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ         NOT NULL DEFAULT now()
);

CREATE INDEX idx_report_runs_client_id ON report_runs (client_id);
CREATE INDEX idx_report_runs_status    ON report_runs (status);


-- ============================================================
-- 8. REPORT_RUN_RESULTS
--    One row per metric per run.
--    raw_payload  → full tool response for debugging
--    narrative    → agent-generated summary for this metric
-- ============================================================
CREATE TABLE report_run_results (
    id                              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    report_run_id                   UUID            NOT NULL
                                        REFERENCES report_runs (id) ON DELETE CASCADE,
    client_metric_id                UUID            NOT NULL
                                        REFERENCES client_metrics (id) ON DELETE RESTRICT,
    -- Which tool config produced this result (nullable in case config was deleted)
    client_metric_tool_config_id    UUID
                                        REFERENCES client_metric_tool_configs (id) ON DELETE SET NULL,
    raw_value                       NUMERIC(18,6),
    raw_payload                     JSONB,
    result_status                   result_status   NOT NULL DEFAULT 'no_data',
    narrative                       TEXT,
    fetched_at                      TIMESTAMPTZ,
    created_at                      TIMESTAMPTZ     NOT NULL DEFAULT now()
);

CREATE INDEX idx_rrr_report_run_id  ON report_run_results (report_run_id);
CREATE INDEX idx_rrr_client_metric  ON report_run_results (client_metric_id);


-- ============================================================
-- UPDATED_AT TRIGGER
-- ============================================================
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'integration_sources',
        'integration_tools',
        'clients',
        'metric_definitions',
        'client_metrics',
        'client_metric_tool_configs',
        'report_runs'
    ] LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%s_updated_at
             BEFORE UPDATE ON %s
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()',
            t, t
        );
    END LOOP;
END;
$$;