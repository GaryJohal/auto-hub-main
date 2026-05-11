-- Add Support Team board to Live QA configuration
INSERT INTO live_qa_config (board_name, is_enabled)
VALUES ('Support Team', TRUE)
ON CONFLICT (board_name) DO NOTHING;
