import os
import psycopg2
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from app.utils.crypto import decrypt_value, encrypt_value


class NableConnector:
    DEFAULT_INTEGRATION_NAME = "nable_ncentral"

    def __init__(self, agent_name: str = "agent-client-analyzer", integration_name: str = DEFAULT_INTEGRATION_NAME):
        self.agent_name = agent_name
        self.integration_name = integration_name
        self.integration_id = None
        self.metadata = {}
        self.credentials: Dict[str, Any] = {}
        self.credential_expires: Dict[str, datetime] = {}
        self.access_token = None
        self.refresh_token = None
        self.jwt_token = None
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
        SELECT credential_key, secret_value, expires_at
        FROM agent_client_analyzer.integration_credentials
        WHERE integration_id = %s;
        """

        try:
            with self._get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(query, (self.agent_name, self.integration_name))
                    result = cur.fetchone()
                    if not result:
                        raise ValueError(f"Integration '{self.integration_name}' not found for agent '{self.agent_name}'")

                    self.integration_id, metadata = result
                    self.metadata = metadata or {}

                    cur.execute(creds_query, (self.integration_id,))
                    creds = cur.fetchall()

                    for key, encrypted_val, expires_at in creds:
                        try:
                            self.credentials[key] = decrypt_value(encrypted_val)
                            if expires_at:
                                self.credential_expires[key] = expires_at
                        except Exception as e:
                            print(f"Failed to decrypt credential for key {key}: {e}")

        except Exception as e:
            print(f"Database error in N-able Connector: {e}")
            raise

        self.access_token = self.credentials.get("access_token")
        self.refresh_token = self.credentials.get("refresh_token")
        self.jwt_token = self._get_stored_credential("jwt_token", "api_token", "token")

    def _get_stored_credential(self, *keys: str) -> Optional[str]:
        for key in keys:
            value = self.credentials.get(key)
            if value:
                return value
        return None

    def _get_base_url(self) -> str:
        base_url = self.metadata.get("server_url") or self.metadata.get("resource_server_hostname") or self.metadata.get("auth_server_hostname")
        if not base_url:
            raise ValueError("Missing server URL in N-able metadata.")

        if not base_url.startswith("http"):
            base_url = f"https://{base_url}"
        return base_url.rstrip("/")

    def _is_token_expired(self, token_key: str) -> bool:
        expires_at = self.credential_expires.get(token_key)
        if not expires_at:
            return False
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= expires_at

    def _persist_credential(self, key: str, value: str, expires_at: Optional[datetime] = None):
        if not self.integration_id:
            raise ValueError("Integration ID is missing; cannot persist credentials.")

        encrypted_value = encrypt_value(value)
        query = """
        INSERT INTO agent_client_analyzer.integration_credentials
            (integration_id, credential_key, secret_value, expires_at)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (integration_id, credential_key)
        DO UPDATE SET secret_value = EXCLUDED.secret_value, expires_at = EXCLUDED.expires_at, updated_at = CURRENT_TIMESTAMP;
        """

        try:
            with self._get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(query, (self.integration_id, key, encrypted_value, expires_at))
                conn.commit()
        except Exception as e:
            print(f"Failed to persist N-able credential '{key}': {e}")
            raise

        self.credentials[key] = value
        if expires_at:
            self.credential_expires[key] = expires_at

    def _persist_tokens(self, data: Dict[str, Any]):
        # N-able N-central response: {"tokens": {"access": {"token": "...", "expirySeconds": N}, "refresh": {...}}}
        tokens = data.get("tokens", {})
        access_info = tokens.get("access", {})
        refresh_info = tokens.get("refresh", {})

        access_token = access_info.get("token")
        expires_in = access_info.get("expirySeconds")
        refresh_token = refresh_info.get("token")
        refresh_expires_in = refresh_info.get("expirySeconds")

        if access_token:
            access_expires_at = None
            if expires_in is not None:
                try:
                    access_expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
                except Exception:
                    access_expires_at = None
            self._persist_credential("access_token", access_token, access_expires_at)
            self.access_token = access_token

        if refresh_token:
            refresh_expires_at = None
            if refresh_expires_in is not None:
                try:
                    refresh_expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(refresh_expires_in))
                except Exception:
                    refresh_expires_at = None
            self._persist_credential("refresh_token", refresh_token, refresh_expires_at)
            self.refresh_token = refresh_token

    def authenticate(self, force: bool = False) -> str:
        """Authenticates to N-able N-central and returns a valid access token."""
        if self.access_token and not force and not self._is_token_expired("access_token"):
            return self.access_token

        if self.refresh_token and not force:
            try:
                return self.refresh_access_token()
            except Exception:
                pass

        if not self.jwt_token:
            raise ValueError("Missing JWT / API token for N-able authentication.")

        token_url = f"{self._get_base_url()}/api/auth/authenticate"
        payload = {"token": self.jwt_token}
        headers = {"Content-Type": "application/json"}

        response = requests.post(token_url, json=payload, headers=headers)
        if response.status_code != 200:
            raise Exception(f"N-able Authentication Failed: Status {response.status_code} | Body {response.text}")

        data = response.json()
        self._persist_tokens(data)
        return self.access_token

    def refresh_access_token(self) -> str:
        if not self.refresh_token:
            raise ValueError("No refresh token available for N-able token refresh.")

        # N-able uses a dedicated /api/auth/refresh endpoint
        token_url = f"{self._get_base_url()}/api/auth/refresh"
        payload = {"token": self.refresh_token}
        headers = {"Content-Type": "application/json"}

        response = requests.post(token_url, json=payload, headers=headers)
        if response.status_code != 200:
            raise Exception(f"N-able Refresh Failed: Status {response.status_code} | Body {response.text}")

        data = response.json()
        self._persist_tokens(data)
        return self.access_token

    def get_session(self) -> requests.Session:
        if not self.access_token or self._is_token_expired("access_token"):
            self.authenticate()

        resource_server = self._get_base_url()
        session = requests.Session()
        session.headers.update({
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        })

        session.base_url = f"{resource_server}/api"
        return session


if __name__ == "__main__":
    connector = NableConnector()
    connector.authenticate()
    session = connector.get_session()
    print(session.get("/tickets").status_code)
