-- Add AI insights columns to ticket_audits
-- Safe to run multiple times (ADD COLUMN IF NOT EXISTS)

ALTER TABLE ticket_audits
    ADD COLUMN IF NOT EXISTS ticket_summary       TEXT,
    ADD COLUMN IF NOT EXISTS strengths            JSONB,
    ADD COLUMN IF NOT EXISTS opportunities        JSONB,
    ADD COLUMN IF NOT EXISTS areas_of_improvement JSONB,
    ADD COLUMN IF NOT EXISTS sentiment_summary    JSONB,
    ADD COLUMN IF NOT EXISTS action_items         JSONB;
