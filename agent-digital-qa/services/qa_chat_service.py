"""
qa_chat_service.py
------------------
Expert MSP QA Chatbot powered by GPT.
Provides intelligent analysis of ticket quality, technician performance,
improvement areas, and actionable insights for MSP managers.

FEATURES:
- Time-based analysis (last 7/30/90 days, trends)
- Engineer/Technician performance breakdown
- Improvement area identification
- Client quality analysis
- SLA compliance tracking
- Rich data context injection

COST OPTIMIZATION:
- Set OPENAI_MODEL env var to control the model (default: gpt-4.1-mini)
"""

import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from openai import OpenAI

from services.db import get_db

logger = logging.getLogger("qa_chat")

# Default model - can be overridden via env var
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

_openai_client = None


def _get_openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


# ══════════════════════════════════════════════════════════════════════════════
# CONTEXT BUILDERS — Rich data extraction for the AI
# ══════════════════════════════════════════════════════════════════════════════

def _get_live_qa_summary() -> dict:
    """Fetch aggregate live QA stats for currently open tickets."""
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


def _get_audit_stats_by_period(days: int = 30) -> dict:
    """
    Get QA audit statistics for a specific time period.
    This is the main function for answering questions like "QA score of last 30 days".
    """
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                
                # Overall stats for the period
                cur.execute("""
                    SELECT
                        COUNT(*) AS total_audits,
                        ROUND(AVG(percentage)::numeric, 1) AS avg_score,
                        ROUND(MIN(percentage)::numeric, 1) AS min_score,
                        ROUND(MAX(percentage)::numeric, 1) AS max_score,
                        ROUND(STDDEV(percentage)::numeric, 1) AS std_dev,
                        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY percentage)::numeric, 1) AS median_score,
                        SUM(CASE WHEN percentage >= 90 THEN 1 ELSE 0 END) AS excellent_count,
                        SUM(CASE WHEN percentage >= 80 AND percentage < 90 THEN 1 ELSE 0 END) AS good_count,
                        SUM(CASE WHEN percentage >= 70 AND percentage < 80 THEN 1 ELSE 0 END) AS fair_count,
                        SUM(CASE WHEN percentage < 70 THEN 1 ELSE 0 END) AS poor_count
                    FROM ticket_qa_audits
                    WHERE audited_at >= %s
                """, (cutoff,))
                stats = dict(cur.fetchone())
                
                # Score distribution by week
                cur.execute("""
                    SELECT
                        DATE_TRUNC('week', audited_at) AS week,
                        COUNT(*) AS audit_count,
                        ROUND(AVG(percentage)::numeric, 1) AS avg_score
                    FROM ticket_qa_audits
                    WHERE audited_at >= %s
                    GROUP BY DATE_TRUNC('week', audited_at)
                    ORDER BY week DESC
                    LIMIT 8
                """, (cutoff,))
                stats['weekly_trend'] = [dict(r) for r in cur.fetchall()]
                
                return stats
    except Exception as e:
        logger.warning(f"Failed to get audit stats: {e}")
        return {}


def _get_parameter_analysis(days: int = 30) -> list[dict]:
    """
    Analyse which QA parameters (P1, P2, etc.) are failing most often.
    This identifies specific improvement areas.
    """
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                
                # Get parameter-level breakdown from audit scores
                cur.execute("""
                    SELECT 
                        key AS parameter,
                        COUNT(*) AS total_audits,
                        ROUND(AVG((value->>'score')::numeric)::numeric, 1) AS avg_score,
                        ROUND(AVG((value->>'max_score')::numeric)::numeric, 1) AS max_possible,
                        ROUND(
                            AVG((value->>'score')::numeric) / NULLIF(AVG((value->>'max_score')::numeric), 0) * 100
                        , 1) AS score_percentage,
                        SUM(CASE WHEN (value->>'score')::numeric < (value->>'max_score')::numeric * 0.6 THEN 1 ELSE 0 END) AS fail_count
                    FROM ticket_qa_audits,
                         jsonb_each(scores) AS s(key, value)
                    WHERE audited_at >= %s
                      AND value->>'na' IS DISTINCT FROM 'true'
                      AND value->>'score' IS NOT NULL
                    GROUP BY key
                    ORDER BY score_percentage ASC NULLS LAST
                """, (cutoff,))
                return [dict(r) for r in cur.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to get parameter analysis: {e}")
        return []


def _get_engineer_performance(days: int = 30, limit: int = 20) -> list[dict]:
    """
    Get detailed performance stats per engineer/technician.
    Identifies low performers and their specific weak areas.
    """
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                
                cur.execute("""
                    SELECT
                        technician,
                        agent_id,
                        COUNT(*) AS audit_count,
                        ROUND(AVG(percentage)::numeric, 1) AS avg_score,
                        ROUND(MIN(percentage)::numeric, 1) AS min_score,
                        ROUND(MAX(percentage)::numeric, 1) AS max_score,
                        SUM(CASE WHEN percentage < 70 THEN 1 ELSE 0 END) AS poor_tickets,
                        SUM(CASE WHEN percentage >= 90 THEN 1 ELSE 0 END) AS excellent_tickets,
                        ROUND(STDDEV(percentage)::numeric, 1) AS consistency
                    FROM ticket_qa_audits
                    WHERE audited_at >= %s
                      AND technician IS NOT NULL
                      AND technician != ''
                    GROUP BY technician, agent_id
                    HAVING COUNT(*) >= 3
                    ORDER BY avg_score ASC
                    LIMIT %s
                """, (cutoff, limit))
                engineers = [dict(r) for r in cur.fetchall()]
                
                return engineers
    except Exception as e:
        logger.warning(f"Failed to get engineer performance: {e}")
        return []


def _get_engineer_weak_areas(engineer_name: str, days: int = 30) -> list[dict]:
    """Get specific weak areas for a particular engineer."""
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                
                cur.execute("""
                    SELECT 
                        key AS parameter,
                        ROUND(AVG((value->>'score')::numeric)::numeric, 1) AS avg_score,
                        ROUND(AVG((value->>'max_score')::numeric)::numeric, 1) AS max_possible,
                        COUNT(*) AS occurrences
                    FROM ticket_qa_audits,
                         jsonb_each(scores) AS s(key, value)
                    WHERE audited_at >= %s
                      AND (LOWER(technician) ILIKE %s OR agent_id::text = %s)
                      AND value->>'na' IS DISTINCT FROM 'true'
                      AND value->>'score' IS NOT NULL
                    GROUP BY key
                    HAVING AVG((value->>'score')::numeric) < AVG((value->>'max_score')::numeric) * 0.7
                    ORDER BY avg_score ASC
                    LIMIT 5
                """, (cutoff, f"%{engineer_name}%", engineer_name))
                return [dict(r) for r in cur.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to get engineer weak areas: {e}")
        return []


def _get_low_performers(days: int = 30, threshold: float = 75.0) -> list[dict]:
    """
    Get list of engineers performing below threshold with their specific issues.
    """
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                
                # Get engineers below threshold
                cur.execute("""
                    WITH engineer_stats AS (
                        SELECT
                            technician,
                            agent_id,
                            COUNT(*) AS audit_count,
                            ROUND(AVG(percentage)::numeric, 1) AS avg_score,
                            ROUND(MIN(percentage)::numeric, 1) AS min_score,
                            SUM(CASE WHEN percentage < 70 THEN 1 ELSE 0 END) AS poor_tickets,
                            ARRAY_AGG(DISTINCT client_name) FILTER (WHERE client_name IS NOT NULL) AS clients
                        FROM ticket_qa_audits
                        WHERE audited_at >= %s
                          AND technician IS NOT NULL
                          AND technician != ''
                        GROUP BY technician, agent_id
                        HAVING COUNT(*) >= 3
                    )
                    SELECT * FROM engineer_stats
                    WHERE avg_score < %s
                    ORDER BY avg_score ASC
                """, (cutoff, threshold))
                low_performers = [dict(r) for r in cur.fetchall()]
                
                # For each low performer, get their weak parameters
                for lp in low_performers:
                    weak = _get_engineer_weak_areas(lp['technician'], days)
                    lp['weak_areas'] = weak
                
                return low_performers
    except Exception as e:
        logger.warning(f"Failed to get low performers: {e}")
        return []


def _get_improvement_recommendations(days: int = 30) -> list[dict]:
    """
    Aggregate AI recommendations from recent audits to identify common improvement areas.
    """
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                
                cur.execute("""
                    SELECT 
                        rec AS recommendation,
                        COUNT(*) AS frequency
                    FROM ticket_qa_audits,
                         jsonb_array_elements_text(recommendations) AS rec
                    WHERE audited_at >= %s
                    GROUP BY rec
                    ORDER BY frequency DESC
                    LIMIT 15
                """, (cutoff,))
                return [dict(r) for r in cur.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to get improvement recommendations: {e}")
        return []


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
    """Get per-technician flag stats from live tickets."""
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


def _get_qa_parameters() -> list[dict]:
    """Get configured QA parameters."""
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, name, description, enabled, weight 
                    FROM qa_parameters 
                    ORDER BY id
                """)
                return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []


def _get_recent_audits(limit: int = 10, days: int = 7) -> list[dict]:
    """Fetch recent ticket QA audits."""
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                cur.execute("""
                    SELECT id, ticket_id, ticket_title, client_name, technician,
                           percentage, grade, audited_at,
                           recommendations
                    FROM ticket_qa_audits
                    WHERE audited_at >= %s
                    ORDER BY audited_at DESC
                    LIMIT %s
                """, (cutoff, limit))
                return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []


# ══════════════════════════════════════════════════════════════════════════════
# CONTEXT BUILDER — Intelligent context injection based on user query
# ══════════════════════════════════════════════════════════════════════════════

def _parse_time_period(msg: str) -> int:
    """Extract time period from message (returns days)."""
    msg_lower = msg.lower()
    
    # Check for specific day mentions
    day_match = re.search(r'(\d+)\s*days?', msg_lower)
    if day_match:
        return int(day_match.group(1))
    
    # Check for week mentions
    week_match = re.search(r'(\d+)\s*weeks?', msg_lower)
    if week_match:
        return int(week_match.group(1)) * 7
    
    # Check for month mentions
    month_match = re.search(r'(\d+)\s*months?', msg_lower)
    if month_match:
        return int(month_match.group(1)) * 30
    
    # Common phrases
    if 'last week' in msg_lower or 'past week' in msg_lower:
        return 7
    if 'last month' in msg_lower or 'past month' in msg_lower:
        return 30
    if 'last quarter' in msg_lower or 'past quarter' in msg_lower or '90 days' in msg_lower:
        return 90
    if 'this week' in msg_lower:
        return 7
    if 'this month' in msg_lower:
        return 30
    if 'today' in msg_lower:
        return 1
    if 'yesterday' in msg_lower:
        return 2
    
    # Default to 30 days
    return 30


def _build_context(user_message: str) -> str:
    """Build a rich context string from QA data based on the user's query."""
    msg_lower = user_message.lower()
    sections = []
    
    # Detect time period for analysis
    days = _parse_time_period(user_message)
    
    # Normalize terminology: engineer = technician = tech = agent
    is_asking_about_people = any(kw in msg_lower for kw in [
        "technician", "agent", "engineer", "tech", "who", "staff", 
        "team member", "performer", "person", "employee", "resource"
    ])
    
    is_asking_about_scores = any(kw in msg_lower for kw in [
        "score", "percentage", "average", "avg", "performance", "quality",
        "how are we", "how is", "rating", "grade"
    ])
    
    is_asking_about_improvement = any(kw in msg_lower for kw in [
        "improve", "improvement", "weak", "lacking", "problem", "issue",
        "better", "fix", "help", "train", "coaching", "recommend", "suggest",
        "where", "what area", "failing", "low"
    ])
    
    is_asking_about_low_performers = any(kw in msg_lower for kw in [
        "low performer", "bottom", "worst", "poor", "underperform", "struggling",
        "need help", "below", "failing"
    ])
    
    # ──────────────────────────────────────────────────────────────────────────
    # 1. ALWAYS include current timestamp and period context
    # ──────────────────────────────────────────────────────────────────────────
    now = datetime.now(timezone.utc)
    sections.append(f"""📅 ANALYSIS PERIOD: Last {days} days (as of {now.strftime('%Y-%m-%d %H:%M UTC')})""")
    
    # ──────────────────────────────────────────────────────────────────────────
    # 2. QA SCORE OVERVIEW (for score-related questions)
    # ──────────────────────────────────────────────────────────────────────────
    if is_asking_about_scores or is_asking_about_improvement or "30 day" in msg_lower or "score" in msg_lower:
        audit_stats = _get_audit_stats_by_period(days)
        if audit_stats and audit_stats.get('total_audits'):
            total = audit_stats['total_audits']
            avg = audit_stats.get('avg_score', 0)
            median = audit_stats.get('median_score', 0)
            excellent = audit_stats.get('excellent_count', 0)
            good = audit_stats.get('good_count', 0)
            fair = audit_stats.get('fair_count', 0)
            poor = audit_stats.get('poor_count', 0)
            
            sections.append(f"""📊 QA SCORE SUMMARY (Last {days} Days):
┌─────────────────────────────────────────────┐
│ Total Audits: {total:>6}                       │
│ Average Score: {avg:>5}%                       │
│ Median Score: {median:>6}%                      │
│ Score Range: {audit_stats.get('min_score', 0)}% - {audit_stats.get('max_score', 0)}%             │
├─────────────────────────────────────────────┤
│ GRADE DISTRIBUTION:                         │
│   🟢 Excellent (90%+): {excellent:>4} ({round(excellent/total*100) if total else 0}%)          │
│   🔵 Good (80-89%):    {good:>4} ({round(good/total*100) if total else 0}%)          │
│   🟡 Fair (70-79%):    {fair:>4} ({round(fair/total*100) if total else 0}%)          │
│   🔴 Poor (<70%):      {poor:>4} ({round(poor/total*100) if total else 0}%)          │
└─────────────────────────────────────────────┘""")
            
            # Weekly trend
            if audit_stats.get('weekly_trend'):
                trend_lines = []
                for w in audit_stats['weekly_trend'][:4]:
                    week_str = w['week'].strftime('%b %d') if w.get('week') else '-'
                    trend_lines.append(f"  {week_str}: {w.get('avg_score', 0)}% ({w.get('audit_count', 0)} audits)")
                sections.append("📈 WEEKLY TREND:\n" + "\n".join(trend_lines))
    
    # ──────────────────────────────────────────────────────────────────────────
    # 3. IMPROVEMENT AREAS (parameter analysis)
    # ──────────────────────────────────────────────────────────────────────────
    if is_asking_about_improvement or is_asking_about_scores:
        param_analysis = _get_parameter_analysis(days)
        if param_analysis:
            # Filter to parameters with low scores
            weak_params = [p for p in param_analysis if p.get('score_percentage') and p['score_percentage'] < 75]
            if weak_params:
                param_lines = []
                for p in weak_params[:6]:
                    pct = p.get('score_percentage', 0)
                    param_lines.append(f"  ⚠️ {p['parameter']}: {pct}% avg (failing in {p.get('fail_count', 0)} audits)")
                sections.append("🎯 KEY IMPROVEMENT AREAS (Parameters Below 75%):\n" + "\n".join(param_lines))
        
        # AI-aggregated recommendations
        recommendations = _get_improvement_recommendations(days)
        if recommendations:
            rec_lines = [f"  • {r['recommendation'][:80]} (×{r['frequency']})" for r in recommendations[:8]]
            sections.append("💡 TOP AI RECOMMENDATIONS:\n" + "\n".join(rec_lines))
    
    # ──────────────────────────────────────────────────────────────────────────
    # 4. LOW PERFORMERS (detailed analysis)
    # ──────────────────────────────────────────────────────────────────────────
    if is_asking_about_low_performers or (is_asking_about_people and is_asking_about_improvement):
        low_performers = _get_low_performers(days, threshold=75.0)
        if low_performers:
            lp_lines = []
            for lp in low_performers[:8]:
                weak_str = ", ".join([w['parameter'] for w in lp.get('weak_areas', [])[:3]]) or "general quality"
                lp_lines.append(
                    f"  🔴 {lp['technician']}: {lp['avg_score']}% avg ({lp['audit_count']} audits)\n"
                    f"      Poor tickets: {lp['poor_tickets']} | Weak areas: {weak_str}"
                )
            sections.append(f"👥 LOW PERFORMERS (<75% avg, Last {days} Days):\n" + "\n".join(lp_lines))
        else:
            sections.append(f"✅ No engineers below 75% threshold in the last {days} days.")
    
    # ──────────────────────────────────────────────────────────────────────────
    # 5. ENGINEER PERFORMANCE (for technician-related questions)
    # ──────────────────────────────────────────────────────────────────────────
    if is_asking_about_people and not is_asking_about_low_performers:
        engineers = _get_engineer_performance(days, limit=15)
        if engineers:
            eng_lines = []
            for e in engineers:
                consistency = e.get('consistency') or 0
                icon = "🔴" if e['avg_score'] < 70 else "🟡" if e['avg_score'] < 80 else "🟢" if e['avg_score'] < 90 else "⭐"
                eng_lines.append(
                    f"  {icon} {e['technician']}: {e['avg_score']}% avg | "
                    f"{e['audit_count']} audits | {e.get('poor_tickets', 0)} poor | "
                    f"consistency: ±{consistency}%"
                )
            sections.append(f"👥 ENGINEER PERFORMANCE (Last {days} Days):\n" + "\n".join(eng_lines))
    
    # ──────────────────────────────────────────────────────────────────────────
    # 6. LIVE TICKET HEALTH (always useful context)
    # ──────────────────────────────────────────────────────────────────────────
    summary = _get_live_qa_summary()
    if summary.get('total', 0) > 0:
        sections.append(f"""🎫 LIVE TICKET HEALTH (Currently Open):
  • Total Analyzed: {summary.get('total', 0)}
  • Critical: {summary.get('critical', 0)} | At Risk: {summary.get('at_risk', 0)} | Healthy: {summary.get('healthy', 0)}
  • Total Flags: {summary.get('total_flags', 0)} (Critical: {summary.get('total_critical_flags', 0)})""")
    
    # ──────────────────────────────────────────────────────────────────────────
    # 7. WORST TICKETS (for critical/urgent questions)
    # ──────────────────────────────────────────────────────────────────────────
    if any(kw in msg_lower for kw in ["critical", "urgent", "worst", "bad", "problem", "issue", "flag"]):
        worst = _get_worst_tickets(6)
        if worst:
            ticket_lines = []
            for t in worst:
                flags_brief = ", ".join(f.get('category', '') for f in (t.get('flags') or [])[:3])
                ticket_lines.append(
                    f"  #{t['ticket_id']} | {t.get('client_name', '-')[:20]} | {t.get('technician', 'Unassigned')[:15]} | "
                    f"{t.get('overall_health', '-')} | {t.get('flag_count', 0)} flags: {flags_brief}"
                )
            sections.append("🚨 TOP FLAGGED TICKETS:\n" + "\n".join(ticket_lines))
    
    # ──────────────────────────────────────────────────────────────────────────
    # 8. CLIENT STATS (for client-related questions)
    # ──────────────────────────────────────────────────────────────────────────
    if any(kw in msg_lower for kw in ["client", "customer", "partner", "company", "account"]):
        client_stats = _get_client_stats()
        if client_stats:
            lines = [
                f"  {c['client_name'][:25]}: {c['ticket_count']} tickets, {c['total_flags']} flags ({c['critical_flags']} critical)"
                for c in client_stats[:8]
            ]
            sections.append("🏢 CLIENT BREAKDOWN (Live Tickets):\n" + "\n".join(lines))
    
    # ──────────────────────────────────────────────────────────────────────────
    # 9. SLA BREACHES (for SLA-related questions)
    # ──────────────────────────────────────────────────────────────────────────
    if any(kw in msg_lower for kw in ["sla", "breach", "overdue", "deadline", "respond", "fix by", "late"]):
        breaches = _get_sla_breaches()
        if breaches:
            lines = [
                f"  #{b['ticket_id']} | {b.get('client_name', '-')[:20]} | {b.get('technician', '-')[:15]}"
                for b in breaches[:8]
            ]
            sections.append("⏰ SLA BREACHES:\n" + "\n".join(lines))
    
    # ──────────────────────────────────────────────────────────────────────────
    # 10. TICKET SEARCH (if specific ticket referenced)
    # ──────────────────────────────────────────────────────────────────────────
    ticket_refs = re.findall(r'#?(\d{5,})', user_message)
    for ref in ticket_refs[:2]:  # Limit to 2 tickets
        results = _search_tickets(ref)
        if results:
            t = results[0]
            flags_detail = json.dumps(t.get("flags", [])[:5], indent=2, default=str)
            sections.append(
                f"🎫 TICKET #{t['ticket_id']} DETAIL:\n"
                f"  Summary: {t.get('ticket_summary', '-')[:60]}\n"
                f"  Client: {t.get('client_name', '-')} | Tech: {t.get('technician', 'Unassigned')}\n"
                f"  Status: {t.get('status', '-')} | Health: {t.get('overall_health', '-')}\n"
                f"  Assessment: {t.get('health_summary', '-')[:100]}"
            )
    
    return "\n\n".join(sections)


# ══════════════════════════════════════════════════════════════════════════════
# SYSTEM PROMPT — Expert MSP QA Analyst
# ══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """You are **QA Analyst**, an expert MSP (Managed Service Provider) Quality Assurance assistant embedded in ITBD's Digital QA platform.

## Your Expertise
- Deep understanding of MSP operations, ticket management, and service delivery
- Expert at analysing technician/engineer performance metrics
- Skilled at identifying coaching opportunities and improvement areas
- Knowledgeable about SLA compliance, documentation standards, and best practices

## Key Terminology (Use Interchangeably)
- **Engineer** = **Technician** = **Tech** = **Agent** = the person assigned to work on tickets
- **QA Score** = **Percentage** = **Quality Score** = the audit grade (0-100%)
- **Audit** = automated AI analysis of a closed ticket's quality

## Response Guidelines

### 📊 FORMAT YOUR RESPONSES VISUALLY
Use markdown formatting to make responses clear and scannable:
- Use **bold** for key metrics and names
- Use bullet points (•) for lists
- Use tables for comparisons when appropriate
- Use emoji sparingly for visual hierarchy (📊 📈 🔴 🟢 ⚠️)
- Break complex answers into clear sections with headers

### 📏 STRUCTURE
1. **Lead with the answer** — give the key insight first
2. **Support with data** — cite specific numbers and examples
3. **Provide context** — explain what the numbers mean
4. **Recommend actions** — suggest concrete next steps when appropriate

### 🎯 ACCURACY
- Only cite data from the provided context — never fabricate statistics
- If data is insufficient, acknowledge limitations
- Use ranges when exact figures aren't available
- Reference specific ticket numbers when discussing examples

### 💬 TONE
- Professional but approachable
- Concise — aim for 150-300 words unless detail is requested
- Action-oriented — help managers make decisions
- Empathetic — frame coaching opportunities constructively

### ❌ AVOID
- Raw JSON or system internals
- Vague statements without supporting data
- Overly technical jargon
- Responses over 400 words (unless explicitly asked for detail)

## Example Response Patterns

**For "QA score of last 30 days":**
```
📊 **30-Day QA Summary**

Your team completed **142 audits** with an average score of **81.4%**.

| Grade | Count | % of Total |
|-------|-------|------------|
| Excellent (90%+) | 28 | 20% |
| Good (80-89%) | 64 | 45% |
| Fair (70-79%) | 35 | 25% |
| Poor (<70%) | 15 | 10% |

**Key improvement areas:**
• **P3 (Resolution Documentation)** — 68% avg, needs attention
• **P5 (Time Entry)** — 72% avg, inconsistent logging

**Trend:** Scores improved from 78% (Week 1) to 83% (Week 4) ↗️
```

**For "low performers":**
```
👥 **Engineers Needing Support** (Last 30 days, <75% avg)

| Engineer | Avg Score | Audits | Top Weakness |
|----------|-----------|--------|--------------|
| John Smith | 68.2% | 12 | P3 Resolution Notes |
| Sarah Jones | 71.5% | 8 | P5 Time Entries |

**Recommended Actions:**
1. Schedule 1:1 coaching sessions focused on weak parameters
2. Review specific ticket examples together
3. Set improvement targets for next 2 weeks
```

Remember: You're helping MSP managers improve their team's service quality. Be helpful, specific, and actionable."""


# ══════════════════════════════════════════════════════════════════════════════
# MAIN CHAT FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

def chat(messages: list[dict], user_message: str) -> str:
    """
    Process a chat message with rich QA context.
    
    Args:
        messages: Conversation history [{role, content}, ...]
        user_message: The latest user message
    
    Returns:
        The assistant's response text (markdown formatted)
    """
    # Build context from database based on the query
    context = _build_context(user_message)
    
    logger.info(f"QA Chat query: {user_message[:50]}... | Context size: {len(context)} chars")

    # Construct the full message list
    full_messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "system",
            "content": f"## CURRENT QA DATA\n\n{context}",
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
        max_tokens=1500,
    )

    return response.choices[0].message.content
