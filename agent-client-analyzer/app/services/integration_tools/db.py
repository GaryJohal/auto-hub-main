from app.utils.db import get_db_connection
import psycopg2.extras

def fetch_all_tools(source_id: str = None):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if source_id:
                cur.execute("""
                    SELECT id, integration_source_id, function_name, display_name, description, params_schema, is_active
                    FROM agent_client_analyzer.integration_tools
                    WHERE integration_source_id = %s
                    ORDER BY display_name
                """, (source_id,))
            else:
                cur.execute("""
                    SELECT id, integration_source_id, function_name, display_name, description, params_schema, is_active
                    FROM agent_client_analyzer.integration_tools
                    ORDER BY display_name
                """)
            return cur.fetchall()
    finally:
        conn.close()

def fetch_tool_by_id(tool_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT id, integration_source_id, function_name, display_name, description, params_schema, is_active
                FROM agent_client_analyzer.integration_tools
                WHERE id = %s
            """, (tool_id,))
            return cur.fetchone()
    finally:
        conn.close()

def insert_tool(payload):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                INSERT INTO agent_client_analyzer.integration_tools
                (integration_source_id, function_name, display_name, description, params_schema)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, integration_source_id, function_name, display_name, description, params_schema, is_active
            """, (
                payload.integration_source_id, payload.function_name, 
                payload.display_name, payload.description, 
                psycopg2.extras.Json(payload.params_schema)
            ))
            conn.commit()
            return cur.fetchone()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def update_tool_record(tool_id: str, payload):
    updates = []
    values = []
    
    if payload.display_name is not None:
        updates.append("display_name = %s")
        values.append(payload.display_name)
    if payload.description is not None:
        updates.append("description = %s")
        values.append(payload.description)
    if payload.params_schema is not None:
        updates.append("params_schema = %s")
        values.append(psycopg2.extras.Json(payload.params_schema))
    if payload.is_active is not None:
        updates.append("is_active = %s")
        values.append(payload.is_active)
        
    if not updates:
        return fetch_tool_by_id(tool_id)
        
    values.append(tool_id)
    query = f"""
        UPDATE agent_client_analyzer.integration_tools
        SET {', '.join(updates)}
        WHERE id = %s
        RETURNING id, integration_source_id, function_name, display_name, description, params_schema, is_active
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

def soft_delete_tool(tool_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE agent_client_analyzer.integration_tools
                SET is_active = false
                WHERE id = %s
            """, (tool_id,))
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
