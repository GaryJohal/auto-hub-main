from .db import fetch_config, upsert_config

def get_agent_config(agent_name: str, config_key: str):
    try:
        return fetch_config(agent_name, config_key)
    except Exception as e:
        return {"error": str(e)}

def save_agent_config(agent_name: str, config_key: str, config_value: dict):
    try:
        success = upsert_config(agent_name, config_key, config_value)
        if success:
            return {"status": "success", "message": f"Config '{config_key}' saved"}
        return {"error": "Failed to save configuration to DB"}
    except Exception as e:
        return {"error": str(e)}
