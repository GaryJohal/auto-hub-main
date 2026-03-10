"""
report_query.py
===============
Read-side queries for report runs.

Separate from report_runner.py (which is write/execution side) to keep
concerns clean. Import this into the router alongside run_report.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import psycopg2
from psycopg2.extras import RealDictCursor

from app.utils.db import get_db_connection


async def get_latest_run(client_id: str) -> Optional[Dict[str, Any]]:
    """
    Return the most recent report_run for the client, with all of its
    report_run_results rows joined to metric name / slug / output_type.

    Returns None if no run exists yet for this client.

    Query strategy:
      1. Find the single latest report_run for the client (ORDER BY created_at DESC LIMIT 1).
      2. Fetch ALL report_run_results WHERE report_run_id = that run's id.
         (Never TOP 1 on results — one run has N results, one per metric.)
      3. Join results → client_metrics → metric_definitions to recover
         metric_name, metric_slug, output_type, metric_unit, and
         visualisation_config for display.
    """
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:

            # ── Step 1: latest run row ────────────────────────────────────
            cur.execute(
                """
                SELECT
                    rr.id            AS run_id,
                    rr.client_id,
                    rr.status,
                    rr.start_period,
                    rr.end_period,
                    rr.started_at,
                    rr.completed_at,
                    rr.error_message,
                    rr.created_at
                FROM agent_client_analyzer.report_runs rr
                WHERE rr.client_id = %s
                ORDER BY rr.created_at DESC
                LIMIT 1
                """,
                (client_id,),
            )
            run_row = cur.fetchone()

            if not run_row:
                return None

            run_id = str(run_row["run_id"])

            # ── Step 2 + 3: all results for this run, with metric meta ────
            cur.execute(
                """
                SELECT
                    rrr.id                          AS result_id,
                    rrr.client_metric_id,
                    rrr.client_metric_tool_config_id,
                    rrr.resolved_value,
                    rrr.resolved_payload,
                    rrr.raw_payload,
                    rrr.result_status               AS status,
                    rrr.processing_log,
                    rrr.fetched_at,
                    -- metric identity (recovered from definition via client_metric)
                    md.name                         AS metric_name,
                    md.slug                         AS metric_slug,
                    md.unit                         AS metric_unit,
                    md.output_type,
                    -- effective mode (client override → definition default)
                    COALESCE(cm.metric_mode, md.default_metric_mode) AS mode,
                    cm.sort_order,
                    -- client-level visualisation config
                    cm.visualisation_config
                FROM agent_client_analyzer.report_run_results rrr
                JOIN agent_client_analyzer.client_metrics cm
                      ON cm.id = rrr.client_metric_id
                JOIN agent_client_analyzer.metric_definitions md
                      ON md.id = cm.metric_definition_id
                WHERE rrr.report_run_id = %s
                ORDER BY cm.sort_order ASC, rrr.fetched_at ASC NULLS LAST
                """,
                (run_id,),
            )
            result_rows = cur.fetchall()

        # ── Assemble response dict ────────────────────────────────────────
        results = [
            {
                "result_id":                  str(r["result_id"]),
                "metric_id":                  str(r["client_metric_id"]),
                "metric_name":                r["metric_name"],
                "metric_slug":                r["metric_slug"],
                "metric_unit":                r["metric_unit"],
                "output_type":                r["output_type"],
                "mode":                       r["mode"],
                "visualisation_config":       r["visualisation_config"],
                "status":                     r["status"],
                "sort_order":                 r["sort_order"],
                "resolved_value":             float(r["resolved_value"]) if r["resolved_value"] is not None else None,
                "resolved_payload":           r["resolved_payload"],
                "raw_payload":                r["raw_payload"],
                "processing_log":             r["processing_log"] or [],
                "fetched_at":                 r["fetched_at"].isoformat() if r["fetched_at"] else None,
            }
            for r in result_rows
        ]

        return {
            "run_id":       run_id,
            "client_id":    str(run_row["client_id"]),
            "status":       run_row["status"],
            "period": {
                "start_date": run_row["start_period"].isoformat() if run_row["start_period"] else None,
                "end_date":   run_row["end_period"].isoformat()   if run_row["end_period"]   else None,
            },
            "started_at":   run_row["started_at"].isoformat()   if run_row["started_at"]   else None,
            "completed_at": run_row["completed_at"].isoformat() if run_row["completed_at"] else None,
            "error_message": run_row["error_message"],
            "results":      results,
        }

    finally:
        conn.close()