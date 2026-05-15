-- ============================================================
-- CLIENT ANALYZER AGENT - DATABASE MIGRATION v2
-- ============================================================
-- Table overview:
--
--   integration_sources        global registry of available integrations
--   integration_tools          tools registered per integration → maps to tools.py
--   clients                    managed clients, synced from a source integration
--   metric_definitions         user-defined (and system) metric catalogue
--   client_metrics             metrics enabled per client
--   client_metric_tool_configs tool wired to a client metric + its runtime params
--   report_runs                triggered report runs per client
--   report_run_results         per-metric result + agent narrative per run
--
-- Existing tables (not redefined here):
--   agent_integrations         live integration instances (credentials, config)
--   audit_logs
--   integration_credentials
--   integration_definitions
-- ============================================================


-- ------------------------------------------------------------
-- SCHEMA & PATH
-- ------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS agent_client_analyzer;
SET search_path TO agent_client_analyzer, public;

-- ------------------------------------------------------------
-- ENUMS
-- ------------------------------------------------------------
CREATE TYPE auth_type AS ENUM (
    'oauth2',         -- e.g. Microsoft Graph, Google, Salesforce
    'basic_auth',     -- username + password (base64)
    'api_key',        -- e.g. OpenAI, Stripe, SendGrid
    'bearer_token',   -- static bearer / PAT
    'certificate',    -- mTLS client certificates
    'hmac',           -- request signing (e.g. AWS, Webhooks)
    'saml',           -- SAML 2.0
    'no_auth'         -- public endpoints
);

CREATE TYPE integration_status AS ENUM (
    'active', 'inactive', 'error', 'expired', 'pending_auth'
);

-- Master catalogue of integration definitions (what the platform supports)
CREATE TABLE integration_definitions (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) UNIQUE NOT NULL,  -- e.g. 'microsoft_graph', 'openai'
    display_name    VARCHAR(150),
    description     TEXT,
    logo_url        TEXT,
    supported_auth_types auth_type[],
    docs_url        TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO integration_definitions (name, display_name, supported_auth_types) VALUES
    ('microsoft_graph', 'Microsoft Graph API',  ARRAY['oauth2']::auth_type[]),
    ('openai',          'OpenAI',               ARRAY['api_key']::auth_type[]),
    ('azure_blob',      'Azure Blob Storage',   ARRAY['bearer_token', 'hmac']::auth_type[]),
    ('smtp_email',      'SMTP Email Server',    ARRAY['basic_auth', 'no_auth']::auth_type[]),
    ('custom_webhook',  'Custom Webhook',       ARRAY['hmac', 'bearer_token', 'no_auth']::auth_type[]),
    ('generic_rest',    'Generic REST API',     ARRAY['api_key', 'basic_auth', 'bearer_token', 'oauth2', 'no_auth']::auth_type[]),
    ('halo-psa',        'Halo PSA',             ARRAY['oauth2']::auth_type[]),
    ('connectwise',     'ConnectWise Manage',   ARRAY['api_key']::auth_type[]),
    ('sharepoint',      'SharePoint',           ARRAY['oauth2']::auth_type[]),
    ('nable_ncentral', 'N-able N-central',     ARRAY['bearer_token']::auth_type[]);

-- One integration instance per agent (an agent may have multiple integrations)
CREATE TABLE agent_integrations (
    id                  SERIAL PRIMARY KEY,
    uuid                UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    agent_id            INT REFERENCES public.agents(id) ON DELETE CASCADE,
    definition_id       INT REFERENCES integration_definitions(id) ON DELETE RESTRICT,
    display_name        VARCHAR(150),              -- friendly label e.g. "Production Graph API"
    auth_type           auth_type NOT NULL,
    status              integration_status NOT NULL DEFAULT 'pending_auth',
    metadata            JSONB,                     -- non-sensitive config (base_url, scopes, tenant_id…)
    last_synced_at      TIMESTAMPTZ,
    last_error          TEXT,
    created_by          INT REFERENCES public.users(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Encrypted credential store — one row per secret field per integration
CREATE TABLE integration_credentials (
    id                  SERIAL PRIMARY KEY,
    integration_id      INT REFERENCES agent_integrations(id) ON DELETE CASCADE,
    credential_key      VARCHAR(100) NOT NULL,     -- e.g. 'access_token', 'refresh_token', 'api_key'
    secret_value        TEXT NOT NULL,             -- pgp_sym_encrypt output (text representation)
    expires_at          TIMESTAMPTZ,               -- NULL = non-expiring
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    rotated_at          TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (integration_id, credential_key)
);

-- =============================================================================
-- AUDIT LOG
-- =============================================================================

CREATE TABLE audit_logs (
    id           BIGSERIAL PRIMARY KEY,
    user_id      INT REFERENCES public.users(id) ON DELETE SET NULL,
    action       VARCHAR(100) NOT NULL,            -- e.g. 'integration.created'
    resource     VARCHAR(100),                     -- table / entity name
    resource_id  VARCHAR(100),                     -- PK of affected row
    old_values   JSONB,
    new_values   JSONB,
    ip_address   INET,
    user_agent   TEXT,
    status       VARCHAR(20) DEFAULT 'success',    -- 'success' | 'failure'
    message      TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_user     ON audit_logs(user_id);
CREATE INDEX idx_audit_resource ON audit_logs(resource, resource_id);
CREATE INDEX idx_audit_created  ON audit_logs(created_at DESC);
CREATE INDEX idx_agent_integrations ON agent_integrations(agent_id, status);
CREATE INDEX idx_integ_creds        ON integration_credentials(integration_id, credential_key);

-- Note: The updated_at triggers for agent_integrations and integration_credentials must be specified with their schema
CREATE TRIGGER trg_agent_integrations_updated_at BEFORE UPDATE ON agent_integrations FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
CREATE TRIGGER trg_integration_creds_updated_at  BEFORE UPDATE ON integration_credentials FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ------------------------------------------------------------
-- V2 REPORT ENUMS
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
-- SEED: integration_sources
-- Run after init.sql and migration_add_date_format.sql
--
-- Inserts the three base integration sources, resolving
-- integration_definition_id by name so this script is
-- portable across environments regardless of SERIAL id values.
-- ============================================================

INSERT INTO agent_client_analyzer.integration_sources
    ( integration_definition_id, integration_path, can_sync_clients, is_active, date_format)
VALUES
    (
        (SELECT id FROM integration_definitions WHERE name = 'connectwise'),
        'integrations/connectwise',
        TRUE,
        TRUE,
        '%Y-%m-%d'
    ),
    (
        (SELECT id FROM integration_definitions WHERE name = 'sharepoint'),
        'integrations/sharepoint',
        FALSE,
        TRUE,
        '%Y-%m-%d'
    ),
    (
        (SELECT id FROM integration_definitions WHERE name = 'halo-psa'),
        'integrations/halopsa',
        TRUE,
        TRUE,
        '%Y-%m-%d'
    ),
    (
        (SELECT id FROM integration_definitions WHERE name = 'nable_ncentral'),
        'integrations/nable',
        TRUE,
        TRUE,
        '%Y-%m-%d'
    )
ON CONFLICT (integration_definition_id) DO NOTHING;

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
                                        REFERENCES integration_sources (id) ON DELETE CASCADE,
    -- The live integration instance used to sync this client
    -- FK to existing agent_integrations (id INTEGER)
    source_agent_integration_id     INTEGER     NOT NULL
                                        REFERENCES agent_integrations (id) ON DELETE CASCADE,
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
    metric_definition_id    UUID        NOT NULL REFERENCES metric_definitions (id) ON DELETE CASCADE,
    is_enabled              BOOLEAN     NOT NULL DEFAULT TRUE,
    target_value            NUMERIC(12,4),
    warning_threshold       NUMERIC(12,4),
    critical_threshold      NUMERIC(12,4),
    sort_order              INTEGER     NOT NULL DEFAULT 0,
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
    agent_integration_id    VARCHAR(255),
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
    start_period    TIMESTAMPTZ,
    end_period      TIMESTAMPTZ,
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

-- ============================================================
-- METRIC DEFINITIONS UPDATE
-- Adds processing config, derivation config, and metric mode
-- to metric_definitions and client_metrics.
-- Adds resolved_value + processing_log to report_run_results.
-- ============================================================


-- ============================================================
-- METRIC OUTPUT TYPES, PROCESSING CONFIG & VISUALISATION
-- ============================================================


-- ------------------------------------------------------------
-- 1. metric_definitions
--    Replaces the previous scalar-only assumption with an
--    explicit output_type. Adds visualisation_config so the
--    report renderer knows how to plot this metric.
-- ------------------------------------------------------------
ALTER TABLE metric_definitions

    -- What shape of data this metric produces.
    -- scalar      → single number, populates resolved_value
    -- categorical → key/value pairs, populates resolved_payload
    -- timeseries  → ordered date+value pairs, populates resolved_payload
    ADD COLUMN output_type                  VARCHAR(20)     NOT NULL DEFAULT 'scalar'
                                            CHECK (output_type IN ('scalar', 'categorical', 'timeseries')),

    -- Default mode: tool or derived (unchanged from previous migration)
    ADD COLUMN default_metric_mode          VARCHAR(20)     NOT NULL DEFAULT 'tool'
                                            CHECK (default_metric_mode IN ('tool', 'derived')),

    -- How to transform raw tool output into the resolved shape.
    -- Shape depends on output_type — documented below.
    ADD COLUMN default_processing_config    JSONB           NOT NULL DEFAULT '{}',

    -- How to compute this metric from other resolved metrics.
    -- Only used when default_metric_mode = 'derived'.
    ADD COLUMN default_derivation_config    JSONB           NOT NULL DEFAULT '{}',

    -- How to render this metric in a report.
    -- Stored on the definition as a sensible default.
    -- Can be overridden at client_metrics level.
    ADD COLUMN default_visualisation_config JSONB           NOT NULL DEFAULT '{}';


-- ------------------------------------------------------------
-- 2. client_metrics
--    Per-client overrides. NULL = inherit from metric_definition.
-- ------------------------------------------------------------
ALTER TABLE client_metrics

    ADD COLUMN metric_mode              VARCHAR(20)
                                        CHECK (metric_mode IN ('tool', 'derived')),

    ADD COLUMN processing_config        JSONB,

    ADD COLUMN derivation_config        JSONB,

    -- Per-client visualisation override (e.g. different chart type)
    ADD COLUMN visualisation_config     JSONB;


-- ------------------------------------------------------------
-- 3. report_run_results
--    Adds resolved_payload for non-scalar output types.
--    resolved_value remains for scalar metrics.
--    Adds processing_log for debug tracing.
-- ------------------------------------------------------------
ALTER TABLE report_run_results

    -- Populated for scalar metrics after processing.
    ADD COLUMN resolved_value       NUMERIC(18, 6),

    -- Populated for categorical and timeseries metrics after processing.
    -- null for scalar metrics.
    ADD COLUMN resolved_payload     JSONB,

    -- Step-by-step log of processing applied.
    ADD COLUMN processing_log       JSONB           NOT NULL DEFAULT '[]';


ALTER TABLE agent_client_analyzer.integration_sources
    ADD COLUMN IF NOT EXISTS date_format VARCHAR(50) NOT NULL DEFAULT '%Y-%m-%d';

-- Seed known connector formats
-- HaloPSA: yyyy-mm-dd
UPDATE agent_client_analyzer.integration_sources isrc
SET    date_format = '%Y-%m-%d'
FROM   agent_client_analyzer.integration_definitions idf
WHERE  isrc.integration_definition_id = idf.id
  AND  idf.name = 'halo-psa';

-- ConnectWise: uses [yyyy-mm-ddTHH:MM:SS] brackets in conditions strings
-- but the raw date param passed to tools is yyyy-mm-dd — tools handle bracketing
UPDATE agent_client_analyzer.integration_sources isrc
SET    date_format = '%Y-%m-%d'
FROM   agent_client_analyzer.integration_definitions idf
WHERE  isrc.integration_definition_id = idf.id
  AND  idf.name = 'connectwise';


CREATE TABLE agent_client_analyzer.client_source_identities (
    id             SERIAL PRIMARY KEY,
    client_id      uuid NOT NULL REFERENCES agent_client_analyzer.clients(id) ON DELETE CASCADE,
    integration_id uuid NOT NULL REFERENCES agent_client_analyzer.integration_sources(id) ON DELETE CASCADE,
    source_id      VARCHAR(255) NOT NULL,   -- the external tool's native ID
    source_name    VARCHAR(255),            -- name as it appears in that tool
    extra_data     JSONB,                   -- any extra metadata from that source
    confidence     NUMERIC(4,3) DEFAULT 1.0, -- 1.0 = manual/certain, <1 = auto-matched
    matched_by     VARCHAR(50),             -- 'manual' | 'auto:name' | 'auto:domain' etc
    matched_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_primary     BOOLEAN NOT NULL DEFAULT FALSE, -- which source is the "master" record
    UNIQUE (integration_id, source_id)     -- a source ID can only map to one client
);

-- ------------------------------------------------------------
-- 4. Effective config view
--    Resolves client-level overrides over definition defaults.
--    Used by the report snapshot query.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_client_metric_effective_config AS
SELECT
    cm.id                                                                       AS client_metric_id,
    cm.client_id,
    cm.metric_definition_id,
    cm.is_enabled,
    cm.target_value,
    cm.warning_threshold,
    cm.critical_threshold,
    md.output_type,
    COALESCE(cm.metric_mode,                md.default_metric_mode)             AS effective_mode,
    COALESCE(cm.processing_config,          md.default_processing_config)       AS effective_processing_config,
    COALESCE(cm.derivation_config,          md.default_derivation_config)       AS effective_derivation_config,
    COALESCE(cm.visualisation_config,       md.default_visualisation_config)    AS effective_visualisation_config,
    md.name                                                                     AS metric_name,
    md.slug                                                                     AS metric_slug,
    md.unit                                                                     AS metric_unit
FROM client_metrics cm
JOIN metric_definitions md ON md.id = cm.metric_definition_id;