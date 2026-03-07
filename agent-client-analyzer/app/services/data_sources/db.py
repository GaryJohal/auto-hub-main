from app.utils.db import get_db_connection
from datetime import datetime

def get_agent_id_by_name(agent_name: str) -> int:
    query = "SELECT id FROM agents WHERE name = %s LIMIT 1"
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(query, (agent_name,))
            res = cur.fetchone()
        conn.close()
        return res[0] if res else None
    except Exception as e:
        print(f"DB Error fetching agent id: {e}")
        return None

def get_definition_id_by_name(definition_name: str) -> int:
    query = "SELECT id FROM agent_client_analyzer.integration_definitions WHERE name = %s LIMIT 1"
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(query, (definition_name,))
            res = cur.fetchone()
        conn.close()
        return res[0] if res else None
    except Exception as e:
        print(f"DB Error fetching definition id: {e}")
        return None

import json

def insert_integration_credential(agent_name: str, integration_name: str, auth_type: str, metadata: dict = None, encrypted_secrets: dict = None) -> bool:
    agent_id = get_agent_id_by_name(agent_name)
    definition_id = get_definition_id_by_name(integration_name)

    if not agent_id or not definition_id:
        error_msg = f"agent_id ({agent_id}) for '{agent_name}' or definition_id ({definition_id}) for '{integration_name}' not found."
        print(f"Error: {error_msg}")
        raise ValueError(error_msg)

    integrations_query = """
    INSERT INTO agent_client_analyzer.agent_integrations 
    (agent_id, definition_id, display_name, auth_type, status, metadata) 
    VALUES (%s, %s, %s, %s, 'active', %s)
    RETURNING id
    """

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # 1. Insert or get Integration ID for this Agent
            check_query = "SELECT id FROM agent_client_analyzer.agent_integrations WHERE agent_id = %s AND definition_id = %s LIMIT 1"
            cur.execute(check_query, (agent_id, definition_id))
            existing_integration = cur.fetchone()
            
            meta_json = json.dumps(metadata) if metadata else None

            if existing_integration:
                integration_id = existing_integration[0]
                cur.execute("UPDATE agent_client_analyzer.agent_integrations SET auth_type = %s, metadata = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s", (auth_type, meta_json, integration_id))
            else:
                cur.execute(integrations_query, (agent_id, definition_id, f"{integration_name} Connection", auth_type, meta_json))
                integration_id = cur.fetchone()[0]

            # 2. Insert or update the encrypted secrets (multi-row mapping)
            if encrypted_secrets:
                upsert_cred_query = """
                INSERT INTO agent_client_analyzer.integration_credentials (integration_id, credential_key, secret_value, expires_at)
                VALUES (%s, %s, %s, NULL)
                ON CONFLICT (integration_id, credential_key) 
                DO UPDATE SET 
                    secret_value = EXCLUDED.secret_value,
                    updated_at = CURRENT_TIMESTAMP
                """
                for key, enc_val in encrypted_secrets.items():
                    cur.execute(upsert_cred_query, (integration_id, key, enc_val))

        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"DB Error inserting credential: {e}")
        raise ValueError(f"Database insertion failed: {e}")

def fetch_agent_integrations(agent_name: str):
    agent_id = get_agent_id_by_name(agent_name)
    if not agent_id:
        return {"error": "Agent not found"}

    query = """
    SELECT 
        ai.id, 
        d.name as integration_name, 
        d.display_name,
        d.logo_url,
        ai.auth_type,
        ai.status,
        ai.updated_at
    FROM agent_client_analyzer.agent_integrations ai
    JOIN agent_client_analyzer.integration_definitions d ON ai.definition_id = d.id
    WHERE ai.agent_id = %s
    ORDER BY ai.updated_at DESC
    """
    
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(query, (agent_id,))
            rows = cur.fetchall()
            
            # Get column names
            colnames = [desc[0] for desc in cur.description]
            results = [dict(zip(colnames, row)) for row in rows]
            
        conn.close()
        return results
    except Exception as e:
        print(f"DB Error fetching integrations: {e}")
        return {"error": "Failed to fetch integrations"}

def fetch_integration_definitions():
    query = """
    SELECT 
        id, 
        name, 
        display_name,
        description,
        logo_url,
        supported_auth_types
    FROM agent_client_analyzer.integration_definitions
    WHERE is_active = TRUE
    ORDER BY display_name
    """
    
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            
            # Get column names
            colnames = [desc[0] for desc in cur.description]
            results = [dict(zip(colnames, row)) for row in rows]
            
        conn.close()
        return results
    except Exception as e:
        print(f"DB Error fetching integration definitions: {e}")
        return {"error": "Failed to fetch integration definitions"}
