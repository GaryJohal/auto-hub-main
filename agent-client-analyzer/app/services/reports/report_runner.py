"""
report_runner.py
================
Core logic for executing a client report run.

Responsibilities:
  1. Load all enabled client_metrics for the client (with tool_configs).
  2. Topologically sort metrics so derived metrics run after their dependencies.
  3. For each tool metric:
       a. Resolve the integration source path → import the correct tools.py module.
       b. Substitute $start_date, $end_date, $client_id in tool_params.
       c. Call the function by name with the resolved params.
       d. Extract + process the raw result (scalar / categorical / timeseries).
  4. For each derived metric:
       a. Aggregate dependent metric values to scalars.
       b. Evaluate the expression using numpy-aware eval.
  5. Persist report_run + report_run_results rows throughout.
  6. Return the full structured result dict to the router.

Schema assumptions (post-fix):
  - client_metric_tool_configs.agent_integration_id  → UUID (FK to agent_integrations.uuid)
  - integration_sources.integration_path             → e.g. "app/integrations/halopsa"
  - integration_tools.function_name                  → exact function in tools.py
"""

from __future__ import annotations

import importlib.util
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.utils.db import get_db_connection

import numpy as np
import psycopg2
import psycopg2.extras
from psycopg2.extras import RealDictCursor


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _load_client(conn, client_id: str) -> Dict[str, Any]:
    """Return the clients row for the given internal UUID."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
           SELECT 
                c.id, 
                c.name, 
                c.slug, 
                c.source_client_id,
                c.integration_source_id, 
                c.source_agent_integration_id,
                -- Primary source identity (the client's own source)
                csi_primary.source_id       AS primary_source_id,
                csi_primary.source_name     AS primary_source_name
            FROM agent_client_analyzer.clients c
            LEFT JOIN agent_client_analyzer.client_source_identities csi_primary
                ON csi_primary.client_id     = c.id
                AND csi_primary.integration_id = c.integration_source_id
                AND csi_primary.is_primary     = TRUE
            WHERE c.id = %s 
            AND c.is_active = TRUE
            """,
            (client_id,),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f"Client '{client_id}' not found or inactive.")
        return dict(row)


def _load_metrics(conn, client_id: str) -> List[Dict[str, Any]]:
    """
    Return all enabled client_metrics for the client, each with:
      - metric definition fields (slug, output_type, …)
      - effective_mode, effective_processing_config, effective_derivation_config
      - tool_configs list (may be empty for derived metrics)
    """
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT
                cm.id,
                cm.client_id,
                cm.is_enabled,
                cm.target_value,
                cm.warning_threshold,
                cm.critical_threshold,
                md.output_type,
                md.name                                                        AS metric_name,
                md.slug                                                        AS metric_slug,
                md.unit                                                        AS metric_unit,
                COALESCE(cm.metric_mode, md.default_metric_mode)               AS effective_mode,
                COALESCE(cm.processing_config, md.default_processing_config)   AS effective_processing_config,
                COALESCE(cm.derivation_config, md.default_derivation_config)   AS effective_derivation_config,
                COALESCE(cm.visualisation_config, md.default_visualisation_config) AS effective_visualisation_config
            FROM agent_client_analyzer.client_metrics cm
            JOIN agent_client_analyzer.metric_definitions md
                  ON md.id = cm.metric_definition_id
            WHERE cm.client_id = %s
              AND cm.is_enabled = TRUE
            ORDER BY cm.created_at
            """,
            (client_id,),
        )
        metrics = [dict(r) for r in cur.fetchall()]

    # Attach tool_configs per metric
    metric_ids = [m["id"] for m in metrics]
    if metric_ids:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    cmtc.id,
                    cmtc.client_metric_id,
                    cmtc.agent_integration_id,
                    cmtc.integration_tool_id,
                    cmtc.tool_params,
                    cmtc.priority,
                    it.function_name,
                    it.integration_source_id,
                    isrc.integration_path
                FROM agent_client_analyzer.client_metric_tool_configs cmtc
                JOIN agent_client_analyzer.integration_tools it
                      ON it.id = cmtc.integration_tool_id
                JOIN agent_client_analyzer.integration_sources isrc
                      ON isrc.id = it.integration_source_id
                WHERE cmtc.client_metric_id = ANY(%s::uuid[])
                  AND cmtc.is_enabled = TRUE
                ORDER BY cmtc.client_metric_id, cmtc.priority ASC
                """,
                (metric_ids,),
            )
            tool_rows = cur.fetchall()

        tool_map: Dict[str, List[Dict]] = {}
        for row in tool_rows:
            mid = str(row["client_metric_id"])
            tool_map.setdefault(mid, []).append(dict(row))

        for m in metrics:
            m["tool_configs"] = tool_map.get(str(m["id"]), [])
    else:
        for m in metrics:
            m["tool_configs"] = []

    return metrics


# ---------------------------------------------------------------------------
# Topological sort
# ---------------------------------------------------------------------------

def _topological_sort(metrics: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Returns metrics ordered so that every derived metric comes after all the
    tool metrics (and other derived metrics) it depends on.

    Raises ValueError on a circular dependency.
    """
    slug_to_metric = {m["metric_slug"]: m for m in metrics}

    visited: set = set()
    in_progress: set = set()
    ordered: List[Dict] = []

    def visit(slug: str):
        if slug in visited:
            return
        if slug in in_progress:
            raise ValueError(f"Circular dependency detected involving metric '{slug}'.")

        metric = slug_to_metric.get(slug)
        if metric is None:
            # Dependency references a metric not in this client's enabled set — skip.
            return

        in_progress.add(slug)

        if metric["effective_mode"] == "derived":
            dep_config = metric["effective_derivation_config"] or {}
            deps = dep_config.get("metrics", [])
            for dep_slug in deps:
                visit(dep_slug.strip())

        in_progress.discard(slug)
        visited.add(slug)
        ordered.append(metric)

    for m in metrics:
        visit(m["metric_slug"])

    return ordered

def _load_source_identities(conn, client_id: str) -> Dict[str, str]:
    """
    Returns a map of integration_source_id (UUID) → source_id (external client ID).
    Used to resolve the correct $client_id per tool config based on its integration.
    """
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT integration_id, source_id
            FROM agent_client_analyzer.client_source_identities
            WHERE client_id = %s
            """,
            (client_id,),
        )
        return {str(row["integration_id"]): str(row["source_id"]) for row in cur.fetchall()}

# ---------------------------------------------------------------------------
# Param substitution
# ---------------------------------------------------------------------------

# Matches $start_date, $end_date, $client_id (case-insensitive for the keyword)
_PLACEHOLDER_RE = re.compile(r'\$(\w+)')

_DEFAULT_DATE_FORMAT = '%Y-%m-%d'

def _format_date(raw: str, fmt: str) -> str:
    """
    Parse the incoming ISO date string (yyyy-mm-dd or yyyy-mm-ddTHH:MM:SS)
    and reformat it to whatever strftime pattern the connector expects.
    Falls back to the original string if parsing fails so an unexpected
    format never silently drops the value.
    """
    # Strip timezone suffix before parsing (+00:00, -05:00, Z)
    normalised = re.sub(r'([+-]\d{2}:\d{2}|Z)$', '', str(raw).strip())
    for parser_fmt in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(normalised, parser_fmt).strftime(fmt)
        except ValueError:
            continue
    return raw  # unrecognised input — pass through as-is

def _substitute_params(
    tool_params: Dict[str, Any],
    start_date: str,
    end_date: str,
    source_client_id: str,
) -> Dict[str, Any]:
    """
    Replace $start_date → start_date, $end_date → end_date, $client_id → source_client_id
    in every string value of tool_params.
    Only substitutes if the placeholder is present — never injects extra keys.
    """
    substitutions = {
        "start_date": _format_date(start_date, _DEFAULT_DATE_FORMAT),
        "end_date":   _format_date(end_date, _DEFAULT_DATE_FORMAT),  # $end_date
        "enddate":    _format_date(end_date, _DEFAULT_DATE_FORMAT),  # $enddate (legacy)
        "client_id":  source_client_id,
    }

    resolved: Dict[str, Any] = {}
    for key, value in tool_params.items():
        if isinstance(value, str):
            def _replace(match: re.Match) -> str:
                placeholder = match.group(1).lower()
                return str(substitutions.get(placeholder, match.group(0)))
            resolved[key] = _PLACEHOLDER_RE.sub(_replace, value)
        else:
            resolved[key] = value

    return resolved


# ---------------------------------------------------------------------------
# Dynamic tool importer
# ---------------------------------------------------------------------------

_module_cache: Dict[str, Any] = {}


APP_DIR = Path(__file__).resolve().parents[2]

def _load_tools_module(integration_path: str):
    """
    DB stores integration path like: 'integrations/halopsa'
    This resolves to module path: 'app.integrations.halopsa.tools'
    """
    integration_path = integration_path.strip().strip("/")

    if integration_path in _module_cache:
        return _module_cache[integration_path]

    module_path = f"app.{integration_path.replace('/', '.')}.tools"

    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError as e:
        raise ModuleNotFoundError(
            f"Could not import tools module '{module_path}' from DB path '{integration_path}'."
        ) from e

    _module_cache[integration_path] = module
    return module


def _call_tool(
    integration_path: str,
    function_name: str,
    resolved_params: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Import the tools module and call function_name(**resolved_params).
    Always returns the standard {success, data, error, status_code} dict.
    """
    module = _load_tools_module(integration_path)

    fn = getattr(module, function_name, None)
    if fn is None:
        return {
            "success": False,
            "status_code": 500,
            "data": None,
            "error": f"Function '{function_name}' not found in '{integration_path}/tools.py'.",
        }

    try:
        result = fn(**resolved_params)
        # Normalise — some tools may return bare data without the wrapper
        if not isinstance(result, dict) or "success" not in result:
            return {"success": True, "status_code": 200, "data": result, "error": None}
        return result
    except Exception as exc:
        return {
            "success": False,
            "status_code": 500,
            "data": None,
            "error": f"Tool '{function_name}' raised: {exc}",
        }


# ---------------------------------------------------------------------------
# Raw result processing
# ---------------------------------------------------------------------------

def _extract_field(data: Any, extract_field: str) -> Any:
    """
    Navigate dot-separated path into data.
    e.g. extract_field="data.results" on {"data": {"results": [...]}}
    """
    if not extract_field:
        return data

    parts = extract_field.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            current = current[int(part)]
        else:
            return None
    return current


def _process_scalar(raw: Any, processing_config: Dict) -> Tuple[Optional[float], Dict]:
    """
    Returns (resolved_value, processing_log_entry).
    Aggregation types: value, sum, avg, count.
    """
    agg_type   = processing_config.get("aggregation_type", "value")
    agg_field  = processing_config.get("aggregation_field", "")

    log = {"aggregation_type": agg_type, "aggregation_field": agg_field}

    # Direct scalar
    if agg_type == "value":
        if isinstance(raw, (int, float)):
            return float(raw), log
        if isinstance(raw, list) and len(raw) == 1:
            val = list(raw[0].values())[0] if isinstance(raw[0], dict) else raw[0]
            return float(val), log
        # Try first value of first dict
        if isinstance(raw, dict):
            val = next(iter(raw.values()), None)
            if val is not None:
                return float(val), log
        log["warning"] = "Could not extract scalar value"
        return None, log

    if not isinstance(raw, list):
        log["warning"] = "Expected list for aggregation"
        return None, log

    values = []
    for item in raw:
        if isinstance(item, dict):
            v = item.get(agg_field) if agg_field else next(iter(item.values()), None)
        else:
            v = item
        if v is not None:
            try:
                values.append(float(v))
            except (TypeError, ValueError):
                pass

    if not values:
        log["warning"] = "No numeric values found for aggregation"
        return None, log

    arr = np.array(values)
    if agg_type == "sum":
        result = float(np.sum(arr))
    elif agg_type == "avg":
        result = float(np.mean(arr))
    elif agg_type == "count":
        result = float(len(arr))
    else:
        result = float(arr[0]) if len(arr) else None

    log["computed_from_n_values"] = len(values)
    return result, log


def _process_categorical(raw: Any, processing_config: Dict) -> Tuple[Optional[List], Dict]:
    """
    Returns (resolved_payload, log).
    Extracts key_field / value_field from each row.
    """
    key_field   = processing_config.get("key_field", "")
    value_field = processing_config.get("value_field", "")
    log = {"key_field": key_field, "value_field": value_field}

    if not isinstance(raw, list):
        log["warning"] = "Expected list for categorical output"
        return None, log

    payload = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        row: Dict[str, Any] = {}
        if key_field:
            row["key"]   = item.get(key_field)
        if value_field:
            try:
                row["value"] = float(item.get(value_field, 0))
            except (TypeError, ValueError):
                row["value"] = item.get(value_field)
        if not key_field and not value_field:
            row = item
        payload.append(row)

    log["row_count"] = len(payload)
    return payload, log


def _process_timeseries(raw: Any, processing_config: Dict) -> Tuple[Optional[List], Dict]:
    """
    Returns (resolved_payload, log).
    Extracts date_field / value_field from each row, sorted by date.
    """
    date_field  = processing_config.get("date_field", "")
    value_field = processing_config.get("value_field", "")
    log = {"date_field": date_field, "value_field": value_field}

    if not isinstance(raw, list):
        log["warning"] = "Expected list for timeseries output"
        return None, log

    payload = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        row: Dict[str, Any] = {}
        if date_field:
            row["date"] = item.get(date_field)
        if value_field:
            try:
                row["value"] = float(item.get(value_field, 0))
            except (TypeError, ValueError):
                row["value"] = item.get(value_field)
        payload.append(row)

    # Sort by date string (ISO format sorts lexicographically correctly)
    if date_field:
        payload.sort(key=lambda r: str(r.get("date") or ""))

    log["row_count"] = len(payload)
    return payload, log


def _process_result(
    raw_data: Any,
    output_type: str,
    processing_config: Dict,
) -> Dict[str, Any]:
    """
    Dispatch to the right processor. Returns:
    {
        resolved_value,    # float | None
        resolved_payload,  # list | None
        processing_log,    # list of log dicts
    }
    """
    extract_field = processing_config.get("extract_field", "")
    extracted = _extract_field(raw_data, extract_field)

    log_entry = {"extract_field": extract_field, "output_type": output_type}
    processing_log = [log_entry]

    resolved_value   = None
    resolved_payload = None

    if output_type == "scalar":
        resolved_value, detail = _process_scalar(extracted, processing_config)
        processing_log.append(detail)

    elif output_type == "categorical":
        resolved_payload, detail = _process_categorical(extracted, processing_config)
        processing_log.append(detail)

    elif output_type == "timeseries":
        resolved_payload, detail = _process_timeseries(extracted, processing_config)
        processing_log.append(detail)

    return {
        "resolved_value":   resolved_value,
        "resolved_payload": resolved_payload,
        "processing_log":   processing_log,
    }


# ---------------------------------------------------------------------------
# Derived metric evaluation
# ---------------------------------------------------------------------------

def _aggregate_to_scalar(resolved_value, resolved_payload, value_field: str = "") -> Optional[float]:
    """
    Collapse a metric result to a single float for use in derived expressions.
    - scalar → use resolved_value directly
    - categorical / timeseries → sum of value_field across all rows
    """
    if resolved_value is not None:
        return float(resolved_value)

    if isinstance(resolved_payload, list):
        values = []
        for item in resolved_payload:
            if not isinstance(item, dict):
                continue
            v = item.get(value_field or "value")
            if v is not None:
                try:
                    values.append(float(v))
                except (TypeError, ValueError):
                    pass
        if values:
            return float(np.sum(values))

    return None


def _evaluate_expression(
    expression: str,
    context: Dict[str, Optional[float]],
) -> Optional[float]:
    """
    Safely evaluate a math expression string.
    context keys are metric slugs mapped to their scalar float values.
    numpy is available as 'np' inside the expression.

    Example expressions:
        "tickets_by_priority / 2"
        "np.sqrt(open_tickets)"
        "(revenue - costs) / revenue * 100"
    """
    safe_globals = {
        "__builtins__": {},
        "np": np,
        "abs": abs,
        "round": round,
        "min": min,
        "max": max,
    }
    safe_globals.update({k: v for k, v in context.items() if v is not None})

    try:
        result = eval(expression, safe_globals)  # noqa: S307
        return float(result)
    except Exception as exc:
        raise ValueError(f"Expression evaluation failed for '{expression}': {exc}") from exc


# ---------------------------------------------------------------------------
# DB persistence helpers
# ---------------------------------------------------------------------------

def _create_report_run(conn, client_id: str, start_period: str, end_period: str) -> str:
    run_id = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO agent_client_analyzer.report_runs
                (id, client_id, status, start_period, end_period, started_at, config_snapshot)
            VALUES (%s, %s, 'running', %s, %s, %s, '{}')
            """,
            (run_id, client_id, start_period, end_period, datetime.now(timezone.utc)),
        )
    conn.commit()
    return run_id


def _update_report_run_status(conn, run_id: str, status: str, error_message: str = None):
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE agent_client_analyzer.report_runs
            SET status = %s,
                completed_at = %s,
                error_message = %s,
                updated_at = NOW()
            WHERE id = %s
            """,
            (status, datetime.now(timezone.utc), error_message, run_id),
        )
    conn.commit()


def _upsert_run_result(
    conn,
    run_id: str,
    client_metric_id: str,
    tool_config_id: Optional[str],
    raw_payload: Any,
    resolved_value: Optional[float],
    resolved_payload: Any,
    result_status: str,
    processing_log: List,
):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO agent_client_analyzer.report_run_results
                (id, report_run_id, client_metric_id, client_metric_tool_config_id,
                 raw_payload, resolved_value, resolved_payload,
                 result_status, processing_log, fetched_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(uuid.uuid4()),
                run_id,
                client_metric_id,
                tool_config_id,
                psycopg2.extras.Json(raw_payload),
                resolved_value,
                psycopg2.extras.Json(resolved_payload),
                result_status,
                psycopg2.extras.Json(processing_log),
                datetime.now(timezone.utc),
            ),
        )
    conn.commit()


def _determine_result_status(
    resolved_value: Optional[float],
    resolved_payload: Any,
    metric: Dict,
    tool_success: bool,
) -> str:
    if not tool_success:
        return "error"
    if resolved_value is None and resolved_payload is None:
        return "no_data"

    if resolved_value is not None:
        crit = metric.get("critical_threshold")
        warn = metric.get("warning_threshold")
        if crit is not None and resolved_value >= float(crit):
            return "critical"
        if warn is not None and resolved_value >= float(warn):
            return "warning"

    return "ok"


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def _run_report_sync(
    client_id: str,
    start_date: str,
    end_date: str,
    run_id: str,
) -> None:
    """
    Synchronous core — all DB I/O and blocking tool calls live here.

    The run_id row has already been created with status='running' by
    run_report() before this function is dispatched to a thread.  This
    function updates the row to 'completed' or 'failed' when it finishes.
    """
    conn = get_db_connection()

    try:
        # 1. Validate client + get source_client_id
        client = _load_client(conn, client_id)

        source_identities = _load_source_identities(conn, client_id)

        # 2. Load all enabled metrics
        metrics = _load_metrics(conn, client_id)
        if not metrics:
            _update_report_run_status(conn, run_id, "completed")
            return

        # 3. Topological sort (tool metrics first, derived after their deps)
        ordered_metrics = _topological_sort(metrics)

        # 4. Execute metrics in order
        # resolved_context: slug → scalar float (used by derived metrics)
        resolved_context: Dict[str, Optional[float]] = {}

        for metric in ordered_metrics:
            metric_slug  = metric["metric_slug"]
            output_type  = metric["output_type"]
            mode         = metric["effective_mode"]
            processing   = metric["effective_processing_config"] or {}
            derivation   = metric["effective_derivation_config"] or {}
            tool_configs = metric.get("tool_configs", [])

            # ----------------------------------------------------------------
            # TOOL METRIC
            # ----------------------------------------------------------------
            if mode == "tool":
                if not tool_configs:
                    _upsert_run_result(
                        conn, run_id, str(metric["id"]), None,
                        None, None, None, "error", []
                    )
                    resolved_context[metric_slug] = None
                    continue

                # Try each tool_config in priority order; stop on first success
                tool_success   = False
                raw_payload    = None
                raw_data       = None
                used_config_id = None
                tool_error     = None

                for tc in tool_configs:
                    integration_source_id = str(tc["integration_source_id"])
                    resolved_source_client_id = source_identities.get(integration_source_id)

                    resolved_params = _substitute_params(
                        tc["tool_params"] or {},
                        start_date,
                        end_date,
                        resolved_source_client_id,
                    )

                    tool_response = _call_tool(
                        tc["integration_path"],
                        tc["function_name"],
                        resolved_params,
                    )

                    used_config_id = str(tc["id"])
                    raw_payload    = {
                        "debug": {
                            "function_name":    tc["function_name"],
                            "integration_path": tc["integration_path"],
                            "raw_tool_params":  tc["tool_params"] or {},
                            "resolved_params":  resolved_params,
                        },
                        "response": tool_response,
                    }

                    if tool_response.get("success"):
                        raw_data     = tool_response.get("data")
                        tool_success = True
                        break
                    else:
                        tool_error = tool_response.get("error")
                        # Try next tool_config (fallback)

                if not tool_success:
                    _upsert_run_result(
                        conn, run_id, str(metric["id"]), used_config_id,
                        raw_payload, None, None, "error", []
                    )
                    resolved_context[metric_slug] = None
                    continue

                # Process the raw result
                processed        = _process_result(raw_data, output_type, processing)
                resolved_value   = processed["resolved_value"]
                resolved_payload = processed["resolved_payload"]
                processing_log   = processed["processing_log"]

                result_status = _determine_result_status(
                    resolved_value, resolved_payload, metric, tool_success
                )

                _upsert_run_result(
                    conn, run_id, str(metric["id"]), used_config_id,
                    raw_payload, resolved_value, resolved_payload,
                    result_status, processing_log,
                )

                # Store scalar for derived metric consumption
                value_field = processing.get("value_field", "value")
                resolved_context[metric_slug] = _aggregate_to_scalar(
                    resolved_value, resolved_payload, value_field
                )

            # ----------------------------------------------------------------
            # DERIVED METRIC
            # ----------------------------------------------------------------
            elif mode == "derived":
                expression = derivation.get("expression", "").strip()
                dep_slugs  = [s.strip() for s in derivation.get("metrics", []) if s.strip()]

                if not expression:
                    _upsert_run_result(
                        conn, run_id, str(metric["id"]), None,
                        None, None, None, "error", []
                    )
                    resolved_context[metric_slug] = None
                    continue

                # Build eval context from resolved dependency slugs
                eval_context: Dict[str, Optional[float]] = {}
                missing_deps: List[str] = []

                for dep in dep_slugs:
                    if dep not in resolved_context:
                        missing_deps.append(dep)
                    else:
                        eval_context[dep] = resolved_context[dep]

                if missing_deps:
                    _upsert_run_result(
                        conn, run_id, str(metric["id"]), None,
                        None, None, None, "error",
                        [{"missing_dependencies": missing_deps}],
                    )
                    resolved_context[metric_slug] = None
                    continue

                processing_log = [
                    {"mode": "derived", "expression": expression, "context": eval_context}
                ]

                try:
                    derived_value = _evaluate_expression(expression, eval_context)
                    result_status = _determine_result_status(
                        derived_value, None, metric, True
                    )

                    _upsert_run_result(
                        conn, run_id, str(metric["id"]), None,
                        {"expression": expression, "context": eval_context},
                        derived_value, None,
                        result_status, processing_log,
                    )

                    resolved_context[metric_slug] = derived_value

                except ValueError as exc:
                    _upsert_run_result(
                        conn, run_id, str(metric["id"]), None,
                        {"expression": expression, "context": eval_context},
                        None, None, "error",
                        processing_log + [{"eval_error": str(exc)}],
                    )
                    resolved_context[metric_slug] = None

            else:
                resolved_context[metric_slug] = None

        # 5. Mark run as completed
        _update_report_run_status(conn, run_id, "completed")

    except Exception as exc:
        _update_report_run_status(conn, run_id, "failed", error_message=str(exc))
        raise

    finally:
        conn.close()


async def run_report(
    client_id: str,
    start_date: str,
    end_date: str,
) -> Dict[str, Any]:
    """
    Entry point called by the FastAPI router.

    Creates a report_run row immediately (status='running') and dispatches
    all blocking work to a thread pool so the HTTP response is returned
    straight away — no gateway timeouts, no frontend confusion.

    The frontend should poll GET /reports/{client_id}/latest (or
    GET /reports/status/{run_id}) until status != 'running'.
    """
    import asyncio
    from concurrent.futures import ThreadPoolExecutor

    # ── 1. Validate the client exists before we accept the request ──────────
    conn = get_db_connection()
    try:
        client = _load_client(conn, client_id)   # raises ValueError if not found
        metrics = _load_metrics(conn, client_id)

        if not metrics:
            return {
                "run_id":    None,
                "client_id": client_id,
                "status":    "completed",
                "message":   "No enabled metrics found for this client.",
                "results":   [],
            }

        # ── 2. Create the DB row — this is the "receipt" we return ──────────
        run_id = _create_report_run(conn, client_id, start_date, end_date)
    finally:
        conn.close()

    # ── 3. Fire-and-forget: run the heavy work in a background thread ────────
    loop = asyncio.get_event_loop()
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"report-{run_id[:8]}")
    loop.run_in_executor(
        executor,
        _run_report_sync,
        client_id,
        start_date,
        end_date,
        run_id,
    )

    # ── 4. Return immediately — frontend polls /latest or /status/{run_id} ──
    return {
        "run_id":    run_id,
        "client_id": client_id,
        "status":    "running",
        "period":    {"start_date": start_date, "end_date": end_date},
        "message":   "Report is being processed. Poll /latest or /status/{run_id} for results.",
    }


async def get_run_status(run_id: str) -> Dict[str, Any]:
    """
    Return the current status + results of a specific run_id.
    Used by the /status/{run_id} polling endpoint.
    """
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    rr.id          AS run_id,
                    rr.client_id,
                    rr.status,
                    rr.start_period,
                    rr.end_period,
                    rr.started_at,
                    rr.completed_at,
                    rr.error_message
                FROM agent_client_analyzer.report_runs rr
                WHERE rr.id = %s
                """,
                (run_id,),
            )
            run = cur.fetchone()

        if not run:
            raise ValueError(f"Run '{run_id}' not found.")

        run = dict(run)

        # Only fetch results once the run has finished
        if run["status"] == "completed":
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT
                        rrr.resolved_value,
                        rrr.resolved_payload,
                        rrr.result_status  AS status,
                        rrr.processing_log,
                        cm.id              AS metric_id,
                        md.slug            AS metric_slug,
                        md.name            AS metric_name,
                        md.output_type,
                        COALESCE(cm.metric_mode, md.default_metric_mode) AS mode,
                        COALESCE(cm.visualisation_config, md.default_visualisation_config) AS visualisation_config,
                        cm.sort_order,
                        md.unit            AS metric_unit
                    FROM agent_client_analyzer.report_run_results rrr
                    JOIN agent_client_analyzer.client_metrics cm
                          ON cm.id = rrr.client_metric_id
                    JOIN agent_client_analyzer.metric_definitions md
                          ON md.id = cm.metric_definition_id
                    WHERE rrr.report_run_id = %s
                    ORDER BY cm.sort_order
                    """,
                    (run_id,),
                )
                results = [dict(r) for r in cur.fetchall()]

            run["results"] = results
            run["period"]  = {"start_date": str(run.pop("start_period")), "end_date": str(run.pop("end_period"))}
        else:
            run["results"] = []

        return run

    finally:
        conn.close()