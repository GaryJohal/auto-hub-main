-- Migration 007: Add indexes to live_qa_results for faster queries
-- These indexes dramatically improve dashboard and list query performance

-- Index for filtering by team (board)
CREATE INDEX IF NOT EXISTS idx_live_qa_results_team ON live_qa_results(team);

-- Index for filtering by health status
CREATE INDEX IF NOT EXISTS idx_live_qa_results_health ON live_qa_results(overall_health);

-- Composite index for the common ORDER BY clause
CREATE INDEX IF NOT EXISTS idx_live_qa_results_sort ON live_qa_results(critical_count DESC, warning_count DESC, analysed_at DESC);

-- Index for ticket_id lookups (already unique constraint, but explicit index helps)
CREATE INDEX IF NOT EXISTS idx_live_qa_results_ticket_id ON live_qa_results(ticket_id);
