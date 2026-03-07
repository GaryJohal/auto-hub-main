from datetime import datetime, timedelta
from app.utils.crypto import encrypt_value
from .db import insert_integration_credential, fetch_agent_integrations, fetch_integration_definitions

def add_new_datasource(agent_name: str, integration_name: str, auth_type: str, metadata: dict = None, secrets: dict = None):
    try:
        encrypted_secrets = {}
        if secrets:
            for key, val in secrets.items():
                encrypted_secrets[key] = encrypt_value(val)
        
        success = insert_integration_credential(
            agent_name=agent_name,
            integration_name=integration_name,
            auth_type=auth_type,
            metadata=metadata,
            encrypted_secrets=encrypted_secrets
        )
        
        if success:
            return {"status": "success", "message": f"Successfully added/updated data source for {integration_name}"}
        return {"error": "Database insertion failed"}
            
    except Exception as e:
        return {"error": str(e)}

def get_datasources(agent_name: str):
    try:
        return fetch_agent_integrations(agent_name)
    except Exception as e:
        return {"error": str(e)}

def get_integration_definitions():
    try:
        return fetch_integration_definitions()
    except Exception as e:
        return {"error": str(e)}
