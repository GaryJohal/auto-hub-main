-- Migration 010: Add missing has_upsell column to live_qa_results
-- Was referenced in SELECT queries but never added in migration 004.
-- Defined as a generated column so it stays in sync with upsell_count automatically.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'live_qa_results' AND column_name = 'has_upsell'
    ) THEN
        ALTER TABLE live_qa_results
            ADD COLUMN has_upsell BOOLEAN GENERATED ALWAYS AS (upsell_count > 0) STORED;
    END IF;
END $$;
