-- Migration 012: Ticket QA board whitelist + global toggles + Live QA global toggles
-- Safe to run multiple times (CREATE TABLE IF NOT EXISTS / ON CONFLICT DO NOTHING)

-- ─── Ticket QA Board Whitelist ───────────────────────────────────────────────
-- Fixed list of boards that can be enabled/disabled for ticket auditing.
-- Strict whitelist: if a board is not in this table, its tickets are skipped.
CREATE TABLE IF NOT EXISTS ticket_qa_boards (
    id          SERIAL PRIMARY KEY,
    board_name  VARCHAR(255) NOT NULL UNIQUE,
    team_id     INTEGER      NOT NULL,
    is_enabled  BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Seed the 5 known boards. MSP Business - Helpdesk and Support Team are enabled
-- by default to preserve existing behaviour; the rest start disabled.
INSERT INTO ticket_qa_boards (board_name, team_id, is_enabled) VALUES
('Backups',                 22, FALSE),
('MSP Business - Helpdesk', 13, TRUE),
('NOC RMM Critical',        34, FALSE),
('NOC RMM Urgent',          35, FALSE),
('Support Team',            56, TRUE)
ON CONFLICT (board_name) DO NOTHING;

-- ─── Ticket QA Global Config ─────────────────────────────────────────────────
-- Single-row table for global Ticket QA feature toggles.
CREATE TABLE IF NOT EXISTS ticket_qa_global_config (
    id                  INTEGER     PRIMARY KEY DEFAULT 1,
    auto_audit_enabled  BOOLEAN     NOT NULL DEFAULT TRUE,
    upsell_enabled      BOOLEAN     NOT NULL DEFAULT TRUE,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO ticket_qa_global_config (id, auto_audit_enabled, upsell_enabled)
VALUES (1, TRUE, TRUE)
ON CONFLICT (id) DO NOTHING;

-- ─── Live QA Global Config ───────────────────────────────────────────────────
-- Single-row table for global Live QA feature toggles.
CREATE TABLE IF NOT EXISTS live_qa_global_config (
    id              INTEGER     PRIMARY KEY DEFAULT 1,
    upsell_enabled  BOOLEAN     NOT NULL DEFAULT TRUE,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO live_qa_global_config (id, upsell_enabled)
VALUES (1, TRUE)
ON CONFLICT (id) DO NOTHING;
