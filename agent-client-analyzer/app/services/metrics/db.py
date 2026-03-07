from app.utils.db import get_db_connection
import psycopg2.extras
from .schemas import MetricDefinitionCreate, MetricDefinitionUpdate

def fetch_all_metrics():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT id, name, slug, description, unit, output_type, default_metric_mode, default_processing_config, default_derivation_config, default_visualisation_config, is_system, is_active, created_at, updated_at
                FROM agent_client_analyzer.metric_definitions
                ORDER BY name ASC
            """)
            return cur.fetchall()
    finally:
        conn.close()

def fetch_metric_by_id(metric_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT id, name, slug, description, unit, output_type, default_metric_mode, default_processing_config, default_derivation_config, default_visualisation_config, is_system, is_active, created_at, updated_at
                FROM agent_client_analyzer.metric_definitions
                WHERE id = %s
            """, (metric_id,))
            return cur.fetchone()
    finally:
        conn.close()

def insert_metric(payload: MetricDefinitionCreate):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                INSERT INTO agent_client_analyzer.metric_definitions
                (name, slug, description, unit, output_type, default_metric_mode, default_processing_config, default_derivation_config, default_visualisation_config, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, name, slug, description, unit, output_type, default_metric_mode, default_processing_config, default_derivation_config, default_visualisation_config, is_system, is_active
            """, (
                payload.name, payload.slug, payload.description, payload.unit, payload.output_type,
                payload.default_metric_mode, psycopg2.extras.Json(payload.default_processing_config), 
                psycopg2.extras.Json(payload.default_derivation_config), psycopg2.extras.Json(payload.default_visualisation_config), payload.is_active
            ))
            conn.commit()
            return cur.fetchone()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def update_metric_record(metric_id: str, payload: MetricDefinitionUpdate):
    updates = []
    values = []
    
    if payload.name is not None:
        updates.append("name = %s")
        values.append(payload.name)
    if payload.description is not None:
        updates.append("description = %s")
        values.append(payload.description)
    if payload.unit is not None:
        updates.append("unit = %s")
        values.append(payload.unit)
    if payload.output_type is not None:
        updates.append("output_type = %s")
        values.append(payload.output_type)
    if payload.default_metric_mode is not None:
        updates.append("default_metric_mode = %s")
        values.append(payload.default_metric_mode)
    if payload.default_processing_config is not None:
        updates.append("default_processing_config = %s")
        values.append(psycopg2.extras.Json(payload.default_processing_config))
    if payload.default_derivation_config is not None:
        updates.append("default_derivation_config = %s")
        values.append(psycopg2.extras.Json(payload.default_derivation_config))
    if payload.default_visualisation_config is not None:
        updates.append("default_visualisation_config = %s")
        values.append(psycopg2.extras.Json(payload.default_visualisation_config))
    if payload.is_active is not None:
        updates.append("is_active = %s")
        values.append(payload.is_active)
        
    if not updates:
        return fetch_metric_by_id(metric_id)
        
    values.append(metric_id)
    query = f"""
        UPDATE agent_client_analyzer.metric_definitions
        SET {', '.join(updates)}
        WHERE id = %s
        RETURNING id, name, slug, description, unit, output_type, default_metric_mode, default_processing_config, default_derivation_config, default_visualisation_config, is_system, is_active
    """
    
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, tuple(values))
            conn.commit()
            return cur.fetchone()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def soft_delete_metric(metric_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM agent_client_analyzer.metric_definitions
                WHERE id = %s
            """, (metric_id,))
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
