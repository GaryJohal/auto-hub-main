-- Flagged for Project feature
-- Adds project-escalation tracking columns to ticket_audits.
-- Service Request tickets where engineers spent > 2 hours are auto-flagged.

ALTER TABLE ticket_audits
    ADD COLUMN IF NOT EXISTS ticket_type          VARCHAR(100),
    ADD COLUMN IF NOT EXISTS time_spent_minutes   INTEGER,
    ADD COLUMN IF NOT EXISTS flagged_for_project  BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS flagged_project_reason JSONB;

CREATE INDEX IF NOT EXISTS idx_ticket_audits_flagged
    ON ticket_audits (flagged_for_project)
    WHERE flagged_for_project = TRUE;
