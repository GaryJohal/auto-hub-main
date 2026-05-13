-- Live QA schema migration
-- Safe to run multiple times (CREATE TABLE IF NOT EXISTS / ADD COLUMN IF NOT EXISTS)

-- ─── Live QA Configuration ──────────────────────────────────────────────────
-- Stores which boards are enabled for live QA and the custom prompt template.
CREATE TABLE IF NOT EXISTS live_qa_config (
    id              SERIAL PRIMARY KEY,
    board_name      VARCHAR(255) NOT NULL UNIQUE,
    is_enabled      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Seed default board
INSERT INTO live_qa_config (board_name, is_enabled)
VALUES ('MSP Business - Helpdesk', TRUE)
ON CONFLICT (board_name) DO NOTHING;

-- ─── Live QA Prompt Template ────────────────────────────────────────────────
-- Single-row table holding the editable system prompt for live ticket analysis.
CREATE TABLE IF NOT EXISTS live_qa_prompt (
    id              SERIAL PRIMARY KEY,
    prompt_template TEXT         NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

INSERT INTO live_qa_prompt (id, prompt_template)
VALUES (1, 'You are a real-time Quality Assurance analyst for an MSP called ITBD.
Analyse the OPEN/IN-PROGRESS support ticket below and identify compliance issues IN REAL TIME.
This ticket is still being worked on — focus on issues that need IMMEDIATE attention.

For each issue found, return a flag object. Only return flags for ACTUAL problems detected.

CRITICAL EVALUATION RULE — END USER NOTES:
Only evaluate notes and actions written by ENGINEERS or TECHNICIANS.
DO NOT flag or score against any note, message, or action originating from the end user (customer/client) who reported the issue — including the initial problem description and any follow-up replies from the client.
When assessing missing_notes, poor_notes, time_entry_issue, or any other flag, consider ONLY notes and actions where an engineer has actively worked on or responded to the ticket.
If the only notes present are from the end user, do NOT raise a missing_notes or poor_notes flag — the engineer has simply not yet had the chance to respond.

FLAG CATEGORIES (use these exact category values):
- sla_breach: SLA response or fix-by deadlines missed or at risk
- missing_notes: No technician notes, or long gaps without progress updates
- poor_notes: Notes lack detail, are unprofessional, or do not follow compliance standards
- missing_resolution: Ticket closed/resolved without resolution notes
- incorrect_closure: Ticket closed without proper customer confirmation or required fields
- scheduling_issue: Missing or incorrect scheduling when workflow requires it
- documentation_gap: Required documentation fields empty or insufficient
- follow_up_missing: Follow-up attempts not meeting the 3-strike policy
- lifecycle_violation: Status transitions not following proper sequence
- time_entry_issue: Time entries missing or inconsistent with activity
- handover_incomplete: Handover notes missing or lacking context
- email_compliance: Email responses unprofessional or missing required elements

TICKET DATA:
{ticket_json}

Return ONLY a JSON object — no markdown fences, no explanation:
{{
  "flags": [
    {{
      "category": "<category from list above>",
      "severity": "<critical|warning|info>",
      "title": "<short 5-10 word title>",
      "detail": "<1-2 sentence explanation referencing actual ticket data>",
      "field_reference": "<which ticket field evidences this issue>"
    }}
  ],
  "overall_health": "<healthy|at_risk|critical>",
  "health_summary": "<2-3 sentence overall assessment of the ticket''s current state>"
}}')
ON CONFLICT (id) DO NOTHING;

-- ─── Live QA Parameters ─────────────────────────────────────────────────────
-- Configurable flag categories with enable/disable and severity overrides.
CREATE TABLE IF NOT EXISTS live_qa_parameters (
    id              SERIAL PRIMARY KEY,
    category        VARCHAR(50)  NOT NULL UNIQUE,
    display_name    VARCHAR(100) NOT NULL,
    description     TEXT,
    is_enabled      BOOLEAN      NOT NULL DEFAULT TRUE,
    default_severity VARCHAR(20) NOT NULL DEFAULT 'warning',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Seed all flag categories
INSERT INTO live_qa_parameters (category, display_name, description, default_severity) VALUES
('sla_breach',          'SLA Breach',                'SLA response or fix-by deadlines missed or at risk',                    'critical'),
('missing_notes',       'Missing Notes',             'No technician notes or long gaps without progress updates',             'warning'),
('poor_notes',          'Poor Note Quality',         'Notes lack detail, unprofessional, or non-compliant',                   'warning'),
('missing_resolution',  'Missing Resolution',        'Ticket closed/resolved without resolution notes',                       'critical'),
('incorrect_closure',   'Incorrect Closure',         'Closed without customer confirmation or required fields',               'critical'),
('scheduling_issue',    'Scheduling Issue',          'Missing or incorrect scheduling when workflow requires it',              'warning'),
('documentation_gap',   'Documentation Gap',         'Required documentation fields empty or insufficient',                   'warning'),
('follow_up_missing',   'Follow-up Missing',         'Follow-up attempts not meeting 3-strike policy',                        'warning'),
('lifecycle_violation', 'Lifecycle Violation',        'Status transitions not following proper sequence',                      'warning'),
('time_entry_issue',    'Time Entry Issue',          'Time entries missing or inconsistent with activity',                     'info'),
('handover_incomplete', 'Handover Incomplete',       'Handover notes missing or lacking context',                             'warning'),
('email_compliance',    'Email Compliance',          'Email responses unprofessional or missing required elements',            'info')
ON CONFLICT (category) DO NOTHING;

-- ─── Live QA Ticket Analysis Results ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS live_qa_results (
    id              SERIAL PRIMARY KEY,
    ticket_id       VARCHAR(50)  NOT NULL,
    ticket_summary  VARCHAR(500),
    client_name     VARCHAR(255),
    team            VARCHAR(255),
    agent_id        INTEGER,
    technician      VARCHAR(255),
    status          VARCHAR(100),
    priority        VARCHAR(50),
    date_occurred   TIMESTAMPTZ,
    sla_fix_by      TIMESTAMPTZ,
    sla_respond_by  TIMESTAMPTZ,
    flags           JSONB        NOT NULL DEFAULT '[]'::jsonb,
    flag_count      INTEGER      NOT NULL DEFAULT 0,
    critical_count  INTEGER      NOT NULL DEFAULT 0,
    warning_count   INTEGER      NOT NULL DEFAULT 0,
    info_count      INTEGER      NOT NULL DEFAULT 0,
    overall_health  VARCHAR(20)  NOT NULL DEFAULT 'healthy',
    health_summary  TEXT,
    raw_ticket      JSONB,
    analysed_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE(ticket_id)
);

CREATE INDEX IF NOT EXISTS idx_live_qa_results_team         ON live_qa_results (team);
CREATE INDEX IF NOT EXISTS idx_live_qa_results_health       ON live_qa_results (overall_health);
CREATE INDEX IF NOT EXISTS idx_live_qa_results_analysed_at  ON live_qa_results (analysed_at DESC);
CREATE INDEX IF NOT EXISTS idx_live_qa_results_critical     ON live_qa_results (critical_count DESC);
