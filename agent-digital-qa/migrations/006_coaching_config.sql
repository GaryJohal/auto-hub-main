-- Migration 006: Ticket QA coaching configuration table
-- Stores editable thresholds for coaching detection.
-- Safe to run multiple times.

CREATE TABLE IF NOT EXISTS ticket_qa_coaching_config (
    id                    SERIAL PRIMARY KEY,
    coaching_threshold    REAL         NOT NULL DEFAULT 80.0,
    critical_params       TEXT[]       NOT NULL DEFAULT ARRAY['P3','P5','P17'],
    min_zero_params       INTEGER      NOT NULL DEFAULT 3,
    updated_at            TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Seed default row if empty
INSERT INTO ticket_qa_coaching_config (id, coaching_threshold, critical_params, min_zero_params)
VALUES (1, 80.0, ARRAY['P3','P5','P17'], 3)
ON CONFLICT (id) DO NOTHING;
