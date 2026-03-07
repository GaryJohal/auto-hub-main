import json
from app.utils.db import get_db_connection

def get_agent_id(agent_name: str):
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

def fetch_config(agent_name: str, config_key: str):
    agent_id = get_agent_id(agent_name)
    if not agent_id:
        return {"error": "Agent not found"}

    query = """
    SELECT config_value 
    FROM agent_configs 
    WHERE agent_id = %s AND config_key = %s
    """
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(query, (agent_id, config_key))
            res = cur.fetchone()
        conn.close()
        return {"config_value": res[0]} if res else {"config_value": {}}
    except Exception as e:
        print(f"DB Error fetching config: {e}")
        return {"error": "Database error"}

def upsert_config(agent_name: str, config_key: str, config_value: dict) -> bool:
    agent_id = get_agent_id(agent_name)
    if not agent_id:
        return False
        
    query = """
    INSERT INTO agent_configs (agent_id, config_key, config_value, is_secret)
    VALUES (%s, %s, %s, false)
    ON CONFLICT (agent_id, config_key) 
    DO UPDATE SET 
        config_value = EXCLUDED.config_value,
        updated_at = CURRENT_TIMESTAMP
    """
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(query, (agent_id, config_key, json.dumps(config_value)))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"DB Error upserting config: {e}")
        return False
