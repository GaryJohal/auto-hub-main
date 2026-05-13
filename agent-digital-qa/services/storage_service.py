import json
import os
from datetime import datetime
from decimal import Decimal

import psycopg2.extras

from services.db import get_db

# ---------------------------------------------------------------------------
# JSON-backed files that are NOT migrated to DB yet (service calls)
# ---------------------------------------------------------------------------
_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

SERVICE_CALL_AUDITS_FILE = os.path.join(_DATA_DIR, "service_call_audits.json")
SERVICE_CALL_SCORE_FILE  = os.path.join(_DATA_DIR, "servicecall_score.json")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _audit_from_row(row) -> dict:
    """Convert a DB row to the same dict shape previously stored in JSON."""
    d = dict(row)
    if isinstance(d.get("percentage"), Decimal):
        d["percentage"] = float(d["percentage"])
    if d.get("audited_at") is not None:
        d["audited_at"] = d["audited_at"].isoformat()
    return d


def _alert_from_row(row) -> dict:
    """Convert a halo_alerts DB row to dict."""
    d = dict(row)
    if d.get("created_at") is not None:
        d["created_at"] = d["created_at"].isoformat()
    return d


# ---------------------------------------------------------------------------
# Ticket audits  (PostgreSQL)
# ---------------------------------------------------------------------------

def load_audits(team: str = None) -> list:
    with get_db() as conn:
        with conn.cursor() as cur:
            if team:
                cur.execute(
                    "SELECT * FROM ticket_audits WHERE team = %s ORDER BY audited_at DESC",
                    (team,),
                )
            else:
                cur.execute("SELECT * FROM ticket_audits ORDER BY audited_at DESC")
            return [_audit_from_row(row) for row in cur.fetchall()]


def get_audit_by_id(audit_id: str) -> dict | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ticket_audits WHERE audit_id = %s", (audit_id,))
            row = cur.fetchone()
            return _audit_from_row(row) if row else None


def get_audited_ticket_ids() -> set:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT ticket_id FROM ticket_audits")
            return {row["ticket_id"] for row in cur.fetchall()}


def _save_audit_row(cur, a: dict, with_project_fields: bool = True) -> None:
    if with_project_fields:
        cur.execute(
            """
            INSERT INTO ticket_audits (
                audit_id, source, audit_type, ticket_id, ticket_title,
                client_name, team, agent_id, technician, audited_at,
                summary, recommendations, scores,
                total_score, max_score, max_possible, percentage, grade,
                ticket_summary, strengths, opportunities,
                areas_of_improvement, sentiment_summary, action_items,
                ticket_type, time_spent_minutes,
                flagged_for_project, flagged_project_reason
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s,
                %s, %s
            )
            ON CONFLICT (audit_id) DO UPDATE SET
                source                 = EXCLUDED.source,
                ticket_title           = EXCLUDED.ticket_title,
                client_name            = EXCLUDED.client_name,
                team                   = EXCLUDED.team,
                agent_id               = EXCLUDED.agent_id,
                technician             = EXCLUDED.technician,
                audited_at             = EXCLUDED.audited_at,
                summary                = EXCLUDED.summary,
                recommendations        = EXCLUDED.recommendations,
                scores                 = EXCLUDED.scores,
                total_score            = EXCLUDED.total_score,
                max_score              = EXCLUDED.max_score,
                max_possible           = EXCLUDED.max_possible,
                percentage             = EXCLUDED.percentage,
                grade                  = EXCLUDED.grade,
                ticket_summary         = EXCLUDED.ticket_summary,
                strengths              = EXCLUDED.strengths,
                opportunities          = EXCLUDED.opportunities,
                areas_of_improvement   = EXCLUDED.areas_of_improvement,
                sentiment_summary      = EXCLUDED.sentiment_summary,
                action_items           = EXCLUDED.action_items,
                ticket_type            = EXCLUDED.ticket_type,
                time_spent_minutes     = EXCLUDED.time_spent_minutes,
                flagged_for_project    = EXCLUDED.flagged_for_project,
                flagged_project_reason = EXCLUDED.flagged_project_reason
            """,
            (
                a.get("audit_id"), a.get("source"), a.get("audit_type", "ticket"),
                a.get("ticket_id"), a.get("ticket_title"), a.get("client_name"),
                a.get("team"), a.get("agent_id"), a.get("technician"), a.get("audited_at"),
                psycopg2.extras.Json(a.get("summary") or []),
                psycopg2.extras.Json(a.get("recommendations") or []),
                psycopg2.extras.Json(a.get("scores") or {}),
                a.get("total_score"), a.get("max_score"), a.get("max_possible"),
                a.get("percentage"), a.get("grade"), a.get("ticket_summary"),
                psycopg2.extras.Json(a.get("strengths") or []),
                psycopg2.extras.Json(a.get("opportunities") or []),
                psycopg2.extras.Json(a.get("areas_of_improvement") or []),
                psycopg2.extras.Json(a.get("sentiment_summary") or {}),
                psycopg2.extras.Json(a.get("action_items") or []),
                a.get("ticket_type"), a.get("time_spent_minutes"),
                a.get("flagged_for_project", False),
                psycopg2.extras.Json(a.get("flagged_project_reason")) if a.get("flagged_project_reason") else None,
            ),
        )
    else:
        # Fallback: migration 008 not yet applied — omit the new columns
        cur.execute(
            """
            INSERT INTO ticket_audits (
                audit_id, source, audit_type, ticket_id, ticket_title,
                client_name, team, agent_id, technician, audited_at,
                summary, recommendations, scores,
                total_score, max_score, max_possible, percentage, grade,
                ticket_summary, strengths, opportunities,
                areas_of_improvement, sentiment_summary, action_items
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
            ON CONFLICT (audit_id) DO UPDATE SET
                source               = EXCLUDED.source,
                ticket_title         = EXCLUDED.ticket_title,
                client_name          = EXCLUDED.client_name,
                team                 = EXCLUDED.team,
                agent_id             = EXCLUDED.agent_id,
                technician           = EXCLUDED.technician,
                audited_at           = EXCLUDED.audited_at,
                summary              = EXCLUDED.summary,
                recommendations      = EXCLUDED.recommendations,
                scores               = EXCLUDED.scores,
                total_score          = EXCLUDED.total_score,
                max_score            = EXCLUDED.max_score,
                max_possible         = EXCLUDED.max_possible,
                percentage           = EXCLUDED.percentage,
                grade                = EXCLUDED.grade,
                ticket_summary       = EXCLUDED.ticket_summary,
                strengths            = EXCLUDED.strengths,
                opportunities        = EXCLUDED.opportunities,
                areas_of_improvement = EXCLUDED.areas_of_improvement,
                sentiment_summary    = EXCLUDED.sentiment_summary,
                action_items         = EXCLUDED.action_items
            """,
            (
                a.get("audit_id"), a.get("source"), a.get("audit_type", "ticket"),
                a.get("ticket_id"), a.get("ticket_title"), a.get("client_name"),
                a.get("team"), a.get("agent_id"), a.get("technician"), a.get("audited_at"),
                psycopg2.extras.Json(a.get("summary") or []),
                psycopg2.extras.Json(a.get("recommendations") or []),
                psycopg2.extras.Json(a.get("scores") or {}),
                a.get("total_score"), a.get("max_score"), a.get("max_possible"),
                a.get("percentage"), a.get("grade"), a.get("ticket_summary"),
                psycopg2.extras.Json(a.get("strengths") or []),
                psycopg2.extras.Json(a.get("opportunities") or []),
                psycopg2.extras.Json(a.get("areas_of_improvement") or []),
                psycopg2.extras.Json(a.get("sentiment_summary") or {}),
                psycopg2.extras.Json(a.get("action_items") or []),
            ),
        )


def save_audits(audits: list) -> None:
    """Upsert every audit record. Matches the full-replace semantics of the old JSON write."""
    if not audits:
        return
    with get_db() as conn:
        with conn.cursor() as cur:
            for a in audits:
                try:
                    _save_audit_row(cur, a, with_project_fields=True)
                except Exception:
                    # New columns not yet available — fall back to base schema
                    conn.rollback()
                    _save_audit_row(cur, a, with_project_fields=False)
                    conn.commit()

    # Bust all dashboard/board caches so the next load reflects the new audit
    from services import cache_service as _cache
    _cache.invalidate_pattern("dashboard:*")
    _cache.invalidate_pattern("boards:*")


# ---------------------------------------------------------------------------
# Paginated audit list  (replaces full-table load for all list views)
# ---------------------------------------------------------------------------

def load_audits_page(
    team: str = None,
    client: str = None,
    agent_id: int = None,
    technician: str = None,
    page: int = 1,
    limit: int = 10,
    since: datetime = None,
) -> dict:
    offset = (page - 1) * limit
    conditions, params = [], []
    if team:
        conditions.append("team = %s")
        params.append(team)
    if since:
        conditions.append("audited_at >= %s")
        params.append(since)
    if client:
        conditions.append("client_name = %s")
        params.append(client)
    if agent_id is not None:
        conditions.append("agent_id = %s")
        params.append(agent_id)
    elif technician:
        conditions.append("COALESCE(NULLIF(TRIM(technician), ''), 'Unknown') = %s")
        params.append(technician)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS cnt FROM ticket_audits {where}", params)
            total = cur.fetchone()["cnt"]
            cur.execute(
                f"SELECT * FROM ticket_audits {where} ORDER BY audited_at DESC LIMIT %s OFFSET %s",
                params + [limit, offset],
            )
            rows = [_audit_from_row(r) for r in cur.fetchall()]

    return {
        "data": rows,
        "total": total,
        "page": page,
        "limit": limit,
        "has_more": (offset + len(rows)) < total,
    }


# ---------------------------------------------------------------------------
# SQL aggregate summaries  (feed Redis cache — no full row scan)
# ---------------------------------------------------------------------------

def get_dashboard_summary(team: str = None, since: datetime = None) -> dict:
    """One-pass aggregate using percentage thresholds — for dashboard views."""
    conditions, params = [], []
    if team:
        conditions.append("team = %s")
        params.append(team)
    if since:
        conditions.append("audited_at >= %s")
        params.append(since)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    COUNT(*)                                                      AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)                           AS average_percentage,
                    COUNT(*) FILTER (WHERE percentage < 70)                      AS below_70_count,
                    COUNT(*) FILTER (WHERE percentage >= 90)                     AS excellent,
                    COUNT(*) FILTER (WHERE percentage >= 70 AND percentage < 90) AS good,
                    COUNT(*) FILTER (WHERE percentage >= 50 AND percentage < 70) AS needs_improvement,
                    COUNT(*) FILTER (WHERE percentage < 50)                      AS poor
                FROM ticket_audits {where}
                """,
                params,
            )
            agg = dict(cur.fetchone())

            cur.execute(
                f"""
                SELECT
                    COALESCE(NULLIF(TRIM(technician), ''), CAST(agent_id AS TEXT), 'Unknown') AS label,
                    agent_id,
                    COUNT(*)                                    AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)          AS average_score
                FROM ticket_audits {where}
                GROUP BY label, agent_id
                ORDER BY average_score DESC
                LIMIT 5
                """,
                params,
            )
            top_techs = [dict(r) for r in cur.fetchall()]

    return {
        "total_audits":        agg["total_audits"],
        "average_percentage":  float(agg["average_percentage"] or 0),
        "below_70_count":      agg["below_70_count"],
        "score_distribution": {
            "excellent":         agg["excellent"],
            "good":              agg["good"],
            "needs_improvement": agg["needs_improvement"],
            "poor":              agg["poor"],
        },
        "top_technicians": [
            {
                "technician":    r["label"],
                "agent_id":      r["agent_id"],
                "average_score": float(r["average_score"] or 0),
                "total_audits":  r["total_audits"],
            }
            for r in top_techs
        ],
    }


def get_boards_summary() -> list:
    """All boards with grade-column aggregate stats — replaces load_audits() + Python grouping."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(TRIM(team), ''), 'Unassigned') AS board_name,
                    COUNT(*)                                        AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)             AS average_score,
                    COUNT(*) FILTER (WHERE grade = 'Excellent')    AS excellent,
                    COUNT(*) FILTER (WHERE grade = 'Good')         AS good,
                    COUNT(*) FILTER (WHERE grade = 'Fair')         AS fair,
                    COUNT(*) FILTER (WHERE grade = 'Poor')         AS poor,
                    COUNT(*) FILTER (WHERE grade = 'Critical')     AS critical
                FROM ticket_audits
                GROUP BY board_name
                ORDER BY board_name
                """
            )
            return [
                {
                    "board_name":   r["board_name"],
                    "total_audits": r["total_audits"],
                    "average_score": float(r["average_score"] or 0),
                    "grade_distribution": {
                        "Excellent": r["excellent"],
                        "Good":      r["good"],
                        "Fair":      r["fair"],
                        "Poor":      r["poor"],
                        "Critical":  r["critical"],
                    },
                }
                for r in cur.fetchall()
            ]


def get_board_stats(team: str) -> dict | None:
    """Header stats for a single board — grade-column aggregate."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*)                                        AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)             AS average_score,
                    COUNT(*) FILTER (WHERE grade = 'Excellent')    AS excellent,
                    COUNT(*) FILTER (WHERE grade = 'Good')         AS good,
                    COUNT(*) FILTER (WHERE grade = 'Fair')         AS fair,
                    COUNT(*) FILTER (WHERE grade = 'Poor')         AS poor,
                    COUNT(*) FILTER (WHERE grade = 'Critical')     AS critical
                FROM ticket_audits
                WHERE team = %s
                """,
                (team,),
            )
            row = dict(cur.fetchone())
    if not row["total_audits"]:
        return None
    return {
        "total_audits":  row["total_audits"],
        "average_score": float(row["average_score"] or 0),
        "grade_distribution": {
            "Excellent": row["excellent"],
            "Good":      row["good"],
            "Fair":      row["fair"],
            "Poor":      row["poor"],
            "Critical":  row["critical"],
        },
    }


def get_board_engineer_summaries(team: str) -> list:
    """Per-engineer aggregate stats for one board — no individual audit rows."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(TRIM(technician), ''), CAST(agent_id AS TEXT), 'Unknown') AS label,
                    agent_id,
                    COUNT(*)                                        AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)             AS average_score,
                    COUNT(*) FILTER (WHERE grade = 'Excellent')    AS excellent,
                    COUNT(*) FILTER (WHERE grade = 'Good')         AS good,
                    COUNT(*) FILTER (WHERE grade = 'Fair')         AS fair,
                    COUNT(*) FILTER (WHERE grade = 'Poor')         AS poor,
                    COUNT(*) FILTER (WHERE grade = 'Critical')     AS critical
                FROM ticket_audits
                WHERE team = %s
                GROUP BY label, agent_id
                ORDER BY average_score DESC
                """,
                (team,),
            )
            return [
                {
                    "label":        r["label"],
                    "agent_id":     r["agent_id"],
                    "total_audits": r["total_audits"],
                    "average_score": float(r["average_score"] or 0),
                    "grade_distribution": {
                        "Excellent": r["excellent"],
                        "Good":      r["good"],
                        "Fair":      r["fair"],
                        "Poor":      r["poor"],
                        "Critical":  r["critical"],
                    },
                }
                for r in cur.fetchall()
            ]


def get_technician_summaries() -> list:
    """All-technician aggregate stats — no individual audit rows."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(TRIM(technician), ''), CAST(agent_id AS TEXT), 'Unknown') AS label,
                    agent_id,
                    COUNT(*)                                                      AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)                           AS average_score,
                    COUNT(*) FILTER (WHERE percentage >= 90)                     AS excellent,
                    COUNT(*) FILTER (WHERE percentage >= 70 AND percentage < 90) AS good,
                    COUNT(*) FILTER (WHERE percentage >= 50 AND percentage < 70) AS needs_improvement,
                    COUNT(*) FILTER (WHERE percentage < 50)                      AS poor
                FROM ticket_audits
                GROUP BY label, agent_id
                ORDER BY average_score DESC
                """
            )
            return [
                {
                    "label":        r["label"],
                    "agent_id":     r["agent_id"],
                    "total_audits": r["total_audits"],
                    "average_score": float(r["average_score"] or 0),
                    "grade_distribution": {
                        "excellent":         r["excellent"],
                        "good":              r["good"],
                        "needs_improvement": r["needs_improvement"],
                        "poor":              r["poor"],
                    },
                }
                for r in cur.fetchall()
            ]


def get_partner_summaries(team: str = None, since: datetime = None) -> list:
    """Per-client aggregate stats — no individual audit rows."""
    conditions, params = [], []
    if team:
        conditions.append("team = %s")
        params.append(team)
    if since:
        conditions.append("audited_at >= %s")
        params.append(since)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    COALESCE(client_name, 'Unknown')                             AS client_name,
                    COUNT(*)                                                      AS total_audits,
                    ROUND(AVG(percentage)::numeric, 1)                           AS average_percentage,
                    COUNT(*) FILTER (WHERE percentage >= 90)                     AS excellent,
                    COUNT(*) FILTER (WHERE percentage >= 70 AND percentage < 90) AS good,
                    COUNT(*) FILTER (WHERE percentage >= 50 AND percentage < 70) AS needs_improvement,
                    COUNT(*) FILTER (WHERE percentage < 50)                      AS poor
                FROM ticket_audits {where}
                GROUP BY client_name
                ORDER BY total_audits DESC
                """,
                params,
            )
            return [
                {
                    "client_name":        r["client_name"],
                    "total_audits":       r["total_audits"],
                    "average_percentage": float(r["average_percentage"] or 0),
                    "score_distribution": {
                        "excellent":         r["excellent"],
                        "good":              r["good"],
                        "needs_improvement": r["needs_improvement"],
                        "poor":              r["poor"],
                    },
                }
                for r in cur.fetchall()
            ]


def load_flagged_audits() -> list:
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM ticket_audits WHERE flagged_for_project = TRUE ORDER BY audited_at DESC"
                )
                return [_audit_from_row(row) for row in cur.fetchall()]
    except Exception:
        return []


def count_flagged_audits() -> int:
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt FROM ticket_audits WHERE flagged_for_project = TRUE")
                return cur.fetchone()["cnt"]
    except Exception:
        # Column may not exist yet if migration 008 hasn't been applied.
        return 0


# ---------------------------------------------------------------------------
# Halo alerts  (PostgreSQL)
# ---------------------------------------------------------------------------

def load_halo_tickets() -> list:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM halo_alerts ORDER BY created_at DESC")
            return [_alert_from_row(row) for row in cur.fetchall()]


def get_halo_alerts_summary() -> dict:
    """Aggregate counts + recent 5 alerts in two targeted queries (no full table load)."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE type = 'coaching') AS coaching_count,
                    COUNT(*) FILTER (WHERE type = 'upsell') AS upsell_count
                FROM halo_alerts
                """
            )
            counts = dict(cur.fetchone())
            cur.execute("SELECT * FROM halo_alerts ORDER BY created_at DESC LIMIT 5")
            recent = [_alert_from_row(row) for row in cur.fetchall()]
    return {
        "total": counts["total"],
        "coaching_count": counts["coaching_count"],
        "upsell_count": counts["upsell_count"],
        "recent": recent,
    }


def save_halo_tickets(tickets: list) -> None:
    """Full replace — mirrors the old JSON write (overwrite entire file).
    Deletes all existing rows then re-inserts the supplied list atomically."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM halo_alerts")
            for t in tickets:
                cur.execute(
                    """
                    INSERT INTO halo_alerts (
                        id, type, dedup_key, halo_ticket_id, halo_ticket_ref,
                        summary, created_at,
                        trigger_type, run_start_audit_id,
                        agent_id, agent_name, streak_length, ticket_ids, score_range,
                        method, client_name, opportunity, ticket_count,
                        tickets_detail, ai_summary
                    ) VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s,
                        %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s
                    )
                    """,
                    (
                        t.get("id"),
                        t.get("type"),
                        t.get("dedup_key"),
                        t.get("halo_ticket_id"),
                        t.get("halo_ticket_ref"),
                        t.get("summary"),
                        t.get("created_at"),
                        t.get("trigger_type"),
                        t.get("run_start_audit_id"),
                        t.get("agent_id"),
                        t.get("agent_name"),
                        t.get("streak_length"),
                        psycopg2.extras.Json(t.get("ticket_ids") or []),
                        psycopg2.extras.Json(t.get("score_range")),
                        t.get("method"),
                        t.get("client_name"),
                        t.get("opportunity"),
                        t.get("ticket_count"),
                        psycopg2.extras.Json(t.get("tickets_detail") or []),
                        t.get("ai_summary"),
                    ),
                )


# ---------------------------------------------------------------------------
# Service call audits  (still JSON — not migrated)
# ---------------------------------------------------------------------------

def load_service_call_score() -> dict | None:
    if not os.path.exists(SERVICE_CALL_SCORE_FILE):
        return None
    with open(SERVICE_CALL_SCORE_FILE, "r") as f:
        return json.load(f)


def load_service_call_audits() -> list:
    if not os.path.exists(SERVICE_CALL_AUDITS_FILE):
        return []
    with open(SERVICE_CALL_AUDITS_FILE, "r") as f:
        return json.load(f)
