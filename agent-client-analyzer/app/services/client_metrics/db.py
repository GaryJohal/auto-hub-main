from app.utils.db import get_db_connection
import psycopg2.extras

def fetch_client_metrics(client_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # Join with metric definitions for UI display, and bring in tool configs
            cur.execute("""
                SELECT 
                    cm.id, cm.client_id, cm.is_enabled, cm.target_value, 
                    cm.warning_threshold, cm.critical_threshold,
                    cm.metric_mode, cm.processing_config, cm.derivation_config, cm.visualisation_config,
                    md.id as metric_definition_id, md.name as metric_name,
                    md.slug as metric_slug, md.unit as metric_unit,
                    (
                        SELECT json_agg(json_build_object(
                            'id', cmtc.id,
                            'agent_integration_id', it.integration_source_id,
                            'integration_tool_id', cmtc.integration_tool_id,
                            'tool_params', cmtc.tool_params,
                            'priority', cmtc.priority
                        ))
                        FROM agent_client_analyzer.client_metric_tool_configs cmtc
                        JOIN agent_client_analyzer.integration_tools it on it.id = cmtc.integration_tool_id
                        WHERE cmtc.client_metric_id = cm.id
                    ) as tool_configs
                FROM agent_client_analyzer.client_metrics cm
                JOIN agent_client_analyzer.metric_definitions md ON cm.metric_definition_id = md.id
                WHERE cm.client_id = %s
                ORDER BY md.name ASC
            """, (client_id,))
            return cur.fetchall()
    finally:
        conn.close()

def fetch_client_metric_by_id(client_id: str, metric_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    cm.id, cm.client_id, cm.is_enabled, cm.target_value, 
                    cm.warning_threshold, cm.critical_threshold,
                    cm.metric_mode, cm.processing_config, cm.derivation_config, cm.visualisation_config, cm.sort_order,
                    md.id as metric_definition_id, md.name as metric_name,
                    (
                        SELECT json_agg(json_build_object(
                            'id', cmtc.id,
                            'agent_integration_id', it.integration_source_id,
                            'integration_tool_id', cmtc.integration_tool_id,
                            'tool_params', cmtc.tool_params,
                            'priority', cmtc.priority
                        ))
                        FROM agent_client_analyzer.client_metric_tool_configs cmtc
                        JOIN agent_client_analyzer.integration_tools it on it.id = cmtc.integration_tool_id
                        WHERE cmtc.client_metric_id = cm.id
                    ) as tool_configs
                FROM agent_client_analyzer.client_metrics cm
                JOIN agent_client_analyzer.metric_definitions md ON cm.metric_definition_id = md.id
                WHERE cm.client_id = %s AND cm.id = %s
            """, (client_id, metric_id))
            return cur.fetchone()
    finally:
        conn.close()

def insert_client_metric_with_tool(client_id: str, payload):
    # Transactional insert
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # 1. Insert Client Metric
            cur.execute("""
                INSERT INTO agent_client_analyzer.client_metrics
                (client_id, metric_definition_id, is_enabled, target_value, warning_threshold, critical_threshold, metric_mode, processing_config, derivation_config, visualisation_config, sort_order)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                client_id, payload.metric_definition_id, payload.is_enabled,
                payload.target_value, payload.warning_threshold, payload.critical_threshold,
                payload.metric_mode, 
                psycopg2.extras.Json(payload.processing_config) if payload.processing_config else None,
                psycopg2.extras.Json(payload.derivation_config) if payload.derivation_config else None,
                psycopg2.extras.Json(payload.visualisation_config) if payload.visualisation_config else None,
                payload.sort_order
            ))
            cm_id = cur.fetchone()["id"]
            
            # 2. Insert Tool Config if provided
            if payload.tool_config:
                tc = payload.tool_config
                
                agent_integration_id = tc.agent_integration_id
                if agent_integration_id is None:
                    cur.execute("""
                        SELECT ai.id 
                        FROM agent_client_analyzer.agent_integrations ai
                        JOIN agent_client_analyzer.integration_sources src ON src.integration_definition_id = ai.definition_id
                        JOIN agent_client_analyzer.integration_tools t ON t.integration_source_id = src.id
                        WHERE t.id = %s
                        LIMIT 1
                    """, (tc.integration_tool_id,))
                    row = cur.fetchone()
                    if not row:
                        raise ValueError("Could not resolve agent_integration_id from the given tool. Please provide it explicitly.")
                    agent_integration_id = row["id"]
                cur.execute("""
                    INSERT INTO agent_client_analyzer.client_metric_tool_configs
                    (client_metric_id, agent_integration_id, integration_tool_id, tool_params, priority)
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    cm_id, agent_integration_id, tc.integration_tool_id, 
                    psycopg2.extras.Json(tc.tool_params), tc.priority
                ))
                
            conn.commit()
            return fetch_client_metric_by_id(client_id, cm_id)
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def update_client_metric_with_tool(client_id: str, metric_id: str, payload):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # 1. Update Core Metric Fields if present
            updates = []
            values = []
            
            if payload.is_enabled is not None:
                updates.append("is_enabled = %s")
                values.append(payload.is_enabled)
            if payload.target_value is not None:
                updates.append("target_value = %s")
                values.append(payload.target_value)
            if payload.warning_threshold is not None:
                updates.append("warning_threshold = %s")
                values.append(payload.warning_threshold)
            if payload.critical_threshold is not None:
                updates.append("critical_threshold = %s")
                values.append(payload.critical_threshold)
            if payload.metric_mode is not None:
                updates.append("metric_mode = %s")
                values.append(payload.metric_mode)
            if payload.processing_config is not None:
                updates.append("processing_config = %s")
                values.append(psycopg2.extras.Json(payload.processing_config))
            if payload.derivation_config is not None:
                updates.append("derivation_config = %s")
                values.append(psycopg2.extras.Json(payload.derivation_config))
            if payload.visualisation_config is not None:
                updates.append("visualisation_config = %s")
                values.append(psycopg2.extras.Json(payload.visualisation_config))
            if payload.sort_order is not None:
                updates.append("sort_order = %s")
                values.append(payload.sort_order)
                
            if updates:
                values.append(metric_id)
                values.append(client_id)
                query = f"""
                    UPDATE agent_client_analyzer.client_metrics
                    SET {', '.join(updates)}, updated_at = NOW()
                    WHERE id = %s AND client_id = %s
                """
                cur.execute(query, tuple(values))

            # 2. Upsert Tool Config if provided 
            # (assuming 1 primary tool config per metric for this UI flow, overriding priority 1)
            if payload.tool_config:
                tc = payload.tool_config
                # We could delete all existing and replace, or upsert by priority = 1. Let's delete existing for pure replacement in this consolidated view.
                cur.execute("DELETE FROM agent_client_analyzer.client_metric_tool_configs WHERE client_metric_id = %s", (metric_id,))
                
                cur.execute("""
                    INSERT INTO agent_client_analyzer.client_metric_tool_configs
                    (client_metric_id, agent_integration_id, integration_tool_id, tool_params, priority)
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    metric_id, tc.agent_integration_id, tc.integration_tool_id, 
                    psycopg2.extras.Json(tc.tool_params), tc.priority
                ))
            
            conn.commit()
            return fetch_client_metric_by_id(client_id, metric_id)
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def delete_client_metric_record(client_id: str, metric_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM agent_client_analyzer.client_metrics
                WHERE client_id = %s AND id = %s
            """, (client_id, metric_id))
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
