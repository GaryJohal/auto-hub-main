-- Ticket QA schema migration
-- Safe to run multiple times (CREATE TABLE IF NOT EXISTS)

CREATE TABLE IF NOT EXISTS ticket_audits (
    audit_id        VARCHAR(36)    PRIMARY KEY,
    source          VARCHAR(20),
    audit_type      VARCHAR(20)    DEFAULT 'ticket',
    ticket_id       VARCHAR(50),
    ticket_title    TEXT,
    client_name     VARCHAR(255),
    team            VARCHAR(255),
    agent_id        INTEGER,
    technician      VARCHAR(255),
    audited_at      TIMESTAMPTZ,
    summary         JSONB,
    recommendations JSONB,
    scores          JSONB,
    total_score     INTEGER,
    max_score       INTEGER,
    max_possible    INTEGER,
    percentage      NUMERIC(5, 2),
    grade           VARCHAR(50)
);

CREATE INDEX IF NOT EXISTS idx_ticket_audits_team        ON ticket_audits (team);
CREATE INDEX IF NOT EXISTS idx_ticket_audits_client_name ON ticket_audits (client_name);
CREATE INDEX IF NOT EXISTS idx_ticket_audits_audited_at  ON ticket_audits (audited_at DESC);
CREATE INDEX IF NOT EXISTS idx_ticket_audits_agent_id    ON ticket_audits (agent_id);

CREATE TABLE IF NOT EXISTS halo_alerts (
    id                  VARCHAR(36)  PRIMARY KEY,
    type                VARCHAR(20),
    dedup_key           VARCHAR(255) UNIQUE,
    halo_ticket_id      INTEGER,
    halo_ticket_ref     VARCHAR(50),
    summary             TEXT,
    created_at          TIMESTAMPTZ,
    -- coaching-specific
    trigger_type        VARCHAR(20),
    run_start_audit_id  VARCHAR(36),
    agent_id            VARCHAR(50),
    agent_name          VARCHAR(255),
    streak_length       INTEGER,
    ticket_ids          JSONB,
    score_range         JSONB,
    -- upsell-specific
    method              VARCHAR(20),
    client_name         VARCHAR(255),
    opportunity         VARCHAR(255),
    ticket_count        INTEGER
);

CREATE INDEX IF NOT EXISTS idx_halo_alerts_type       ON halo_alerts (type);
CREATE INDEX IF NOT EXISTS idx_halo_alerts_created_at ON halo_alerts (created_at DESC);
