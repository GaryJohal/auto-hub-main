-- Migration 004: Upsell Opportunity & Coaching Required
-- Adds coaching and upsell detection to live QA ticket analysis.
-- Safe to run multiple times.

-- ─── Add coaching + upsell columns to live_qa_results ───────────────────────
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='live_qa_results' AND column_name='coaching_required') THEN
        ALTER TABLE live_qa_results ADD COLUMN coaching_required BOOLEAN NOT NULL DEFAULT FALSE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='live_qa_results' AND column_name='coaching_reasons') THEN
        ALTER TABLE live_qa_results ADD COLUMN coaching_reasons JSONB NOT NULL DEFAULT '[]'::jsonb;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='live_qa_results' AND column_name='upsell_opportunities') THEN
        ALTER TABLE live_qa_results ADD COLUMN upsell_opportunities JSONB NOT NULL DEFAULT '[]'::jsonb;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='live_qa_results' AND column_name='upsell_count') THEN
        ALTER TABLE live_qa_results ADD COLUMN upsell_count INTEGER NOT NULL DEFAULT 0;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_live_qa_results_coaching ON live_qa_results (coaching_required) WHERE coaching_required = TRUE;
CREATE INDEX IF NOT EXISTS idx_live_qa_results_upsell   ON live_qa_results (upsell_count DESC) WHERE upsell_count > 0;

-- ─── Upsell Opportunity Prompt Template ─────────────────────────────────────
-- Separate editable prompt for stakeholders to control upsell detection logic.
CREATE TABLE IF NOT EXISTS live_qa_upsell_prompt (
    id              SERIAL PRIMARY KEY,
    prompt_template TEXT         NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

INSERT INTO live_qa_upsell_prompt (id, prompt_template)
VALUES (1, 'You are a senior MSP Sales & Services Strategist with 15+ years of experience in Managed Service Provider operations.

Your goal is to identify REAL, ACTIONABLE upsell and cross-sell opportunities hidden within this support ticket.

As an MSP industry expert, look for these revenue opportunities:

🔑 LICENSE & SOFTWARE OPPORTUNITIES:
- Software licenses nearing expiry or already expired (Microsoft 365, antivirus, backup software, RMM agents, etc.)
- Outdated software versions that need upgrading to newer paid tiers
- Users on basic/free tiers who would benefit from premium features
- Missing essential software (no backup solution, no MFA, no EDR, etc.)

🛡️ WARRANTY & HARDWARE LIFECYCLE:
- Hardware warranty expiry indicators (age of devices, EOL mentions)
- Devices showing performance issues that indicate replacement needed
- Servers, switches, firewalls, or UPS units past their lifecycle
- Printers, scanners, or peripherals needing managed print services

📋 MANAGED SERVICE GAPS:
- Client not on a managed backup plan but experiencing data issues
- No disaster recovery plan mentioned despite business-critical systems
- Missing or inadequate monitoring (no RMM, no SIEM, no alerting)
- Network issues suggesting need for managed network services
- Security incidents indicating need for managed security services (MDR/SOC)

☁️ CLOUD & INFRASTRUCTURE:
- On-premises infrastructure that could benefit from cloud migration
- Hybrid cloud optimization opportunities
- Azure/AWS/M365 tier upgrades based on usage patterns
- Email security gateway, archiving, or compliance solutions needed

📞 SERVICE PLAN UPGRADES:
- Client on break-fix but tickets suggest they need a managed plan
- Current SLA tier inadequate for their ticket volume/criticality
- After-hours support needs not covered by current plan
- VIP/priority support upsell for key stakeholders

🔒 SECURITY & COMPLIANCE:
- Missing MFA, conditional access, or zero-trust components
- Compliance gaps (HIPAA, PCI-DSS, SOC2, Cyber Essentials)
- No security awareness training for end users
- Penetration testing or vulnerability assessment needs
- Dark web monitoring, phishing simulation services

📊 BUSINESS CONTINUITY:
- No documented BCP/DR plan
- Single points of failure in infrastructure
- Missing redundancy (ISP, power, server)

TICKET DATA:
{ticket_json}

For each opportunity found, return:
- type: The category (license_expiry, warranty_lifecycle, service_gap, cloud_opportunity, plan_upgrade, security_compliance, business_continuity)
- title: Short actionable title (5-10 words)
- detail: 2-3 sentence explanation of the opportunity with revenue justification
- confidence: high/medium/low — how confident are you this is a real opportunity?
- estimated_value: low/medium/high/premium — estimated deal size
- urgency: immediate/short_term/long_term — when should this be actioned?
- evidence: What in the ticket data supports this opportunity?

IMPORTANT: Only flag REAL opportunities backed by evidence in the ticket data. Do NOT fabricate opportunities.

Return ONLY a JSON object — no markdown fences, no explanation:
{{
  "upsell_opportunities": [
    {{
      "type": "<category>",
      "title": "<short title>",
      "detail": "<explanation with revenue justification>",
      "confidence": "<high|medium|low>",
      "estimated_value": "<low|medium|high|premium>",
      "urgency": "<immediate|short_term|long_term>",
      "evidence": "<what ticket data supports this>"
    }}
  ],
  "has_opportunities": true|false,
  "summary": "<1-2 sentence executive summary of upsell potential for this client>"
}}')
ON CONFLICT (id) DO NOTHING;
