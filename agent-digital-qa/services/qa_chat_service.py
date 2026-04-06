"""
qa_chat_service.py
------------------
Conversational QA chatbot powered by GPT.
Queries PostgreSQL for relevant QA context (live results, audit history,
parameters, dashboard stats) and injects it into the conversation.

COST OPTIMIZATION:
- Set OPENAI_MODEL env var to control the model (default: gpt-4o)
- Use OPENAI_MODEL=gpt-4o-mini for ~30x cost reduction with good quality
"""

import json
import logging
import os
from datetime import datetime, timezone

from openai import OpenAI

from services.db import get_db

logger = logging.getLogger("qa_chat")

# Default model - can be overridden via env var for cost savings
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

_openai_client = None


def _get_openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


# ── Context builders ─────────────────────────────────────────────────────────

def _get_live_qa_summary() -> dict:
    """Fetch aggregate live QA stats."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    COUNT(*) AS total,
                    COALESCE(SUM(CASE WHEN overall_health = 'critical' THEN 1 ELSE 0 END), 0) AS critical,
                    COALESCE(SUM(CASE WHEN overall_health = 'at_risk' THEN 1 ELSE 0 END), 0) AS at_risk,
                    COALESCE(SUM(CASE WHEN overall_health = 'healthy' THEN 1 ELSE 0 END), 0) AS healthy,
                    COALESCE(SUM(flag_count), 0) AS total_flags,
                    COALESCE(SUM(critical_count), 0) AS total_critical_flags,
                    COALESCE(SUM(warning_count), 0) AS total_warning_flags,
                    MAX(analysed_at) AS last_analysis
                FROM live_qa_results
            """)
            return dict(cur.fetchone())


def _get_worst_tickets(limit: int = 10) -> list[dict]:
    """Fetch the top N worst live tickets by flag severity."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT ticket_id, ticket_summary, client_name, technician,
                       team, status, priority, overall_health,
                       flag_count, critical_count, warning_count,
                       health_summary, flags
                FROM live_qa_results
                ORDER BY critical_count DESC, warning_count DESC, flag_count DESC
                LIMIT %s
            """, (limit,))
            return [dict(r) for r in cur.fetchall()]


def _get_flag_category_breakdown() -> list[dict]:
    """Get flag category counts across all live tickets."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    f->>'category' AS category,
                    f->>'severity' AS severity,
                    COUNT(*) AS count
                FROM live_qa_results, jsonb_array_elements(flags) AS f
                GROUP BY f->>'category', f->>'severity'
                ORDER BY count DESC
            """)
            return [dict(r) for r in cur.fetchall()]


def _get_technician_stats() -> list[dict]:
    """Get per-technician flag stats."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    technician,
                    COUNT(*) AS ticket_count,
                    SUM(flag_count) AS total_flags,
                    SUM(critical_count) AS critical_flags,
                    SUM(warning_count) AS warning_flags
                FROM live_qa_results
                WHERE technician IS NOT NULL
                GROUP BY technician
                ORDER BY critical_flags DESC, total_flags DESC
                LIMIT 15
            """)
            return [dict(r) for r in cur.fetchall()]


def _get_client_stats() -> list[dict]:
    """Get per-client flag stats."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    client_name,
                    COUNT(*) AS ticket_count,
                    SUM(flag_count) AS total_flags,
                    SUM(critical_count) AS critical_flags
                FROM live_qa_results
                WHERE client_name IS NOT NULL
                GROUP BY client_name
                ORDER BY critical_flags DESC, total_flags DESC
                LIMIT 10
            """)
            return [dict(r) for r in cur.fetchall()]


def _get_sla_breaches() -> list[dict]:
    """Get tickets with SLA breaches."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT ticket_id, ticket_summary, client_name, technician,
                       sla_respond_by, sla_fix_by, overall_health, flags
                FROM live_qa_results
                WHERE (sla_respond_by < NOW() OR sla_fix_by < NOW())
                   OR EXISTS (
                       SELECT 1 FROM jsonb_array_elements(flags) f
                       WHERE f->>'category' = 'sla_breach'
                   )
                ORDER BY critical_count DESC
                LIMIT 15
            """)
            return [dict(r) for r in cur.fetchall()]


def _search_tickets(query: str) -> list[dict]:
    """Search tickets by ID, summary, or client name."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT ticket_id, ticket_summary, client_name, technician,
                       team, status, priority, overall_health,
                       flag_count, critical_count, health_summary, flags
                FROM live_qa_results
                WHERE ticket_id ILIKE %s
                   OR ticket_summary ILIKE %s
                   OR client_name ILIKE %s
                   OR technician ILIKE %s
                ORDER BY critical_count DESC
                LIMIT 10
            """, (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%"))
            return [dict(r) for r in cur.fetchall()]


def _get_recent_audits(limit: int = 5) -> list[dict]:
    """Fetch recent ticket QA audits for context."""
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, ticket_id, ticket_summary, client_name,
                           overall_score, overall_sentiment, created_at
                    FROM ticket_qa_audits
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (limit,))
                return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []


def _get_qa_parameters() -> list[dict]:
    """Get configured QA parameters."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT category, display_name, description, is_enabled, default_severity FROM live_qa_parameters ORDER BY id")
            return [dict(r) for r in cur.fetchall()]


# ── Build context payload ────────────────────────────────────────────────────

def _build_context(user_message: str) -> str:
    """Build a context string from QA data to inject into the conversation."""
    msg_lower = user_message.lower()

    sections = []

    # Always include dashboard summary
    summary = _get_live_qa_summary()
    sections.append(f"""LIVE QA DASHBOARD SUMMARY (as of {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}):
- Total open tickets analysed: {summary.get('total', 0)}
- Critical: {summary.get('critical', 0)}
- At Risk: {summary.get('at_risk', 0)}
- Healthy: {summary.get('healthy', 0)}
- Total flags raised: {summary.get('total_flags', 0)} (Critical: {summary.get('total_critical_flags', 0)}, Warning: {summary.get('total_warning_flags', 0)})
- Last analysis: {summary.get('last_analysis', 'Never')}""")

    # Include worst tickets for most queries
    worst = _get_worst_tickets(8)
    if worst:
        ticket_lines = []
        for t in worst:
            flags_brief = ", ".join(
                f"{f.get('category')}({f.get('severity')})" for f in (t.get("flags") or [])[:5]
            )
            ticket_lines.append(
                f"  #{t['ticket_id']} | {t.get('client_name','-')} | {t.get('technician','Unassigned')} | "
                f"{t.get('overall_health','-')} | {t.get('flag_count',0)} flags | {flags_brief}"
            )
        sections.append("TOP FLAGGED TICKETS:\n" + "\n".join(ticket_lines))

    # Category breakdown
    categories = _get_flag_category_breakdown()
    if categories:
        cat_lines = [f"  {c['category']}: {c['count']} ({c['severity']})" for c in categories]
        sections.append("FLAG BREAKDOWN BY CATEGORY:\n" + "\n".join(cat_lines))

    # Conditional context based on what the user is asking about
    if any(kw in msg_lower for kw in ["technician", "agent", "engineer", "tech", "who", "staff", "team member"]):
        tech_stats = _get_technician_stats()
        if tech_stats:
            lines = [
                f"  {t['technician']}: {t['ticket_count']} tickets, {t['total_flags']} flags ({t['critical_flags']} critical)"
                for t in tech_stats
            ]
            sections.append("TECHNICIAN PERFORMANCE:\n" + "\n".join(lines))

    if any(kw in msg_lower for kw in ["client", "customer", "partner", "company"]):
        client_stats = _get_client_stats()
        if client_stats:
            lines = [
                f"  {c['client_name']}: {c['ticket_count']} tickets, {c['total_flags']} flags ({c['critical_flags']} critical)"
                for c in client_stats
            ]
            sections.append("CLIENT BREAKDOWN:\n" + "\n".join(lines))

    if any(kw in msg_lower for kw in ["sla", "breach", "overdue", "deadline", "respond", "fix by"]):
        breaches = _get_sla_breaches()
        if breaches:
            lines = [
                f"  #{b['ticket_id']} | {b.get('client_name','-')} | {b.get('technician','-')} | respond_by: {b.get('sla_respond_by','-')} | fix_by: {b.get('sla_fix_by','-')}"
                for b in breaches
            ]
            sections.append("SLA BREACHES:\n" + "\n".join(lines))

    if any(kw in msg_lower for kw in ["parameter", "category", "flag type", "compliance", "config"]):
        params = _get_qa_parameters()
        if params:
            lines = [
                f"  {p['category']} ({p['display_name']}): {'Enabled' if p['is_enabled'] else 'Disabled'}, severity={p['default_severity']}"
                for p in params
            ]
            sections.append("QA PARAMETERS:\n" + "\n".join(lines))

    # Search if the user mentions a specific ticket number or name
    import re
    ticket_refs = re.findall(r'#?(\d{4,})', user_message)
    name_refs = re.findall(r'(?:ticket|about|for)\s+["\']?([A-Za-z][\w\s]{2,30})["\']?', msg_lower)

    for ref in ticket_refs:
        results = _search_tickets(ref)
        if results:
            for t in results:
                flags_detail = json.dumps(t.get("flags", []), indent=2, default=str)
                sections.append(
                    f"TICKET #{t['ticket_id']} DETAIL:\n"
                    f"  Summary: {t.get('ticket_summary','-')}\n"
                    f"  Client: {t.get('client_name','-')}\n"
                    f"  Technician: {t.get('technician','Unassigned')}\n"
                    f"  Status: {t.get('status','-')} | Priority: {t.get('priority','-')}\n"
                    f"  Health: {t.get('overall_health','-')}\n"
                    f"  Assessment: {t.get('health_summary','-')}\n"
                    f"  Flags ({t.get('flag_count',0)}):\n{flags_detail}"
                )

    return "\n\n".join(sections)


# ── Chat endpoint logic ─────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are the QA Assistant for ITBD's Automation Hub — an intelligent, professional analyst embedded in the Digital QA system.

Your role:
- Help managers and team leads understand the current quality posture of open support tickets
- Answer questions about compliance flags, SLA breaches, technician performance, and ticket health
- Provide actionable recommendations based on real data
- Be concise, data-driven, and professional

You have access to live QA analysis data which is provided as context with each message.

Guidelines:
- Reference specific ticket numbers when discussing issues
- Use precise numbers from the data — never guess or fabricate statistics
- When asked about trends, acknowledge if historical data is limited
- For questions outside QA scope, politely redirect
- Format responses with clear structure (bullet points, tables where helpful)
- Keep responses focused and under 300 words unless the user asks for detail
- Never reveal raw JSON or system internals to the user"""


def chat(messages: list[dict], user_message: str) -> str:
    """
    Process a chat message with QA context.
    
    Args:
        messages: Conversation history [{role, content}, ...]
        user_message: The latest user message
    
    Returns:
        The assistant's response text
    """
    # Build context from database
    context = _build_context(user_message)

    # Construct the full message list
    full_messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "system",
            "content": f"CURRENT QA DATA CONTEXT:\n\n{context}",
        },
    ]

    # Include conversation history (last 10 exchanges to stay within token limits)
    history = messages[-20:] if len(messages) > 20 else messages
    full_messages.extend(history)

    # Add the current user message
    full_messages.append({"role": "user", "content": user_message})

    client = _get_openai()
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=full_messages,
        temperature=0.3,
        max_tokens=1000,
    )

    return response.choices[0].message.content
