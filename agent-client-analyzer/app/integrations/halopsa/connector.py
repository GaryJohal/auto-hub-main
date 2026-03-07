import os
import psycopg2
import requests
from typing import Dict, Any, Optional
from app.utils.crypto import decrypt_value

class HaloPSAConnector:
    def __init__(self, agent_name: str = "agent-client-analyzer", integration_name: str = "halo-psa"):
        self.agent_name = agent_name
        self.integration_name = integration_name
        self.metadata = {}
        self.credentials = {}
        self.access_token = None
        self._load_config()

    def _get_db_connection(self):
        return psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.getenv("DB_NAME", "agent_rbac"),
            user=os.getenv("DB_USER", "admin"),
            password=os.getenv("DB_PASSWORD", "password")
        )

    def _load_config(self):
        """Fetches metadata and encrypted credentials from the agent_client_analyzer schema."""
        query = """
        SELECT ai.id, ai.metadata
        FROM agent_client_analyzer.agent_integrations ai
        JOIN public.agents a ON ai.agent_id = a.id
        JOIN agent_client_analyzer.integration_definitions idf ON ai.definition_id = idf.id
        WHERE a.name = %s AND idf.name = %s LIMIT 1;
        """
        
        creds_query = """
        SELECT credential_key, secret_value 
        FROM agent_client_analyzer.integration_credentials 
        WHERE integration_id = %s;
        """

        try:
            with self._get_db_connection() as conn:
                with conn.cursor() as cur:
                    # 1. Get Integration ID & Metadata
                    cur.execute(query, (self.agent_name, self.integration_name))
                    result = cur.fetchone()
                    if not result:
                        raise ValueError(f"Integration '{self.integration_name}' not found for agent '{self.agent_name}'")
                    
                    integration_id, metadata = result
                    self.metadata = metadata or {}

                    # 2. Get Credentials
                    cur.execute(creds_query, (integration_id,))
                    creds = cur.fetchall()
                    
                    for key, encrypted_val in creds:
                        try:
                            self.credentials[key] = decrypt_value(encrypted_val)
                        except Exception as e:
                            print(f"Failed to decrypt credential for key {key}: {e}")
                            
        except Exception as e:
            print(f"Database error in HaloPSA Connector: {e}")
            raise

    def authenticate(self) -> str:
        """Performs OAuth2 Client Credentials flow to retrieve access token."""
        auth_server = self.metadata.get("auth_server_hostname")
        # Fallback to resource server if no dedicated auth server is provided
        if not auth_server:
            auth_server = self.metadata.get("resource_server_hostname")
            
        if not auth_server:
            raise ValueError("No authentication server hostname configured in integration metadata.")
            
        client_id = self.credentials.get("client_id")
        client_secret = self.credentials.get("client_secret")
        
        if not client_id or not client_secret:
            raise ValueError("Missing client_id or client_secret for HaloPSA.")

        # Ensure protocol
        if not auth_server.startswith("http"):
            auth_server = f"https://{auth_server}"
            
        if auth_server.endswith("/auth/token"):
            token_url = auth_server
        else:
            token_url = f"{auth_server.rstrip('/')}/auth/token"
        
        payload = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "all"
        }

        # Some Halo tenants require tenant URL parameter
        tenant_id = self.metadata.get("tenant_id")
        if tenant_id:
            payload["tenant"] = tenant_id

        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }

        response = requests.post(token_url, data=payload, headers=headers)
        
        if response.status_code != 200:
            raise Exception(f"HaloPSA Authentication Failed: Status {response.status_code} | Body {response.text}")
            
        data = response.json()
        self.access_token = data.get("access_token")
        return self.access_token

    def get_session(self) -> requests.Session:
        """Returns a configured requests Session with base URL and Auth headers injected."""
        if not self.access_token:
            self.authenticate()
            
        resource_server = self.metadata.get("resource_server_hostname")
        if not resource_server:
            raise ValueError("Missing resource_server_hostname in HaloPSA metadata.")
            
        if not resource_server.startswith("http"):
            resource_server = f"https://{resource_server}"

        session = requests.Session()
        session.headers.update({
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        })
        
        resource_server = resource_server.rstrip('/')
        if resource_server.endswith('/api'):
            session.base_url = resource_server
        else:
            session.base_url = f"{resource_server}/api"
        return session

if __name__ == "__main__":
    connector = HaloPSAConnector()
    connector.authenticate()
    session = connector.get_session()
    print(session.get("/Tickets").json())