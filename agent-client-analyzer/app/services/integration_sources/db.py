from app.utils.db import get_db_connection
import psycopg2.extras

def fetch_all_sources():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT s.id, s.integration_path, s.can_sync_clients, s.is_active,
                       d.name, d.display_name, d.logo_url
                FROM agent_client_analyzer.integration_sources s
                JOIN agent_client_analyzer.integration_definitions d ON d.id = s.integration_definition_id
                WHERE s.is_active = true
                ORDER BY d.display_name
            """)
            return cur.fetchall()
    finally:
        conn.close()

def fetch_source_by_id(source_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT s.id, s.integration_path, s.can_sync_clients, s.is_active,
                       d.name, d.display_name, d.logo_url
                FROM agent_client_analyzer.integration_sources s
                JOIN agent_client_analyzer.integration_definitions d ON d.id = s.integration_definition_id
                WHERE s.id = %s
            """, (source_id,))
            return cur.fetchone()
    finally:
        conn.close()

def fetch_tools_by_source_id(source_id: str):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT id, function_name, display_name, description, params_schema, is_active
                FROM agent_client_analyzer.integration_tools
                WHERE integration_source_id = %s AND is_active = true
                ORDER BY display_name
            """, (source_id,))
            return cur.fetchall()
    finally:
        conn.close()
