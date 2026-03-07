import os
import base64
import psycopg2
import requests
from typing import Dict, Any
from app.utils.crypto import decrypt_value


class ConnectWiseConnector:
    def __init__(self, agent_name: str = "agent-client-analyzer", integration_name: str = "connectwise"):
        self.agent_name = agent_name
        self.integration_name = integration_name
        self.metadata: Dict[str, Any] = {}
        self.credentials: Dict[str, str] = {}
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
        query = """
        SELECT ai.id, ai.metadata
        FROM agent_client_analyzer.agent_integrations ai
        JOIN public.agents a ON ai.agent_id = a.id
        JOIN agent_client_analyzer.integration_definitions idf ON ai.definition_id = idf.id
        WHERE a.name = %s AND idf.name = %s
        LIMIT 1;
        """

        creds_query = """
        SELECT credential_key, secret_value
        FROM agent_client_analyzer.integration_credentials
        WHERE integration_id = %s;
        """

        try:
            with self._get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(query, (self.agent_name, self.integration_name))
                    result = cur.fetchone()
                    if not result:
                        raise ValueError(
                            f"Integration '{self.integration_name}' not found for agent '{self.agent_name}'"
                        )

                    integration_id, metadata = result
                    self.metadata = metadata or {}

                    cur.execute(creds_query, (integration_id,))
                    for key, encrypted_val in cur.fetchall():
                        try:
                            self.credentials[key] = decrypt_value(encrypted_val)
                        except Exception as exc:
                            print(f"Failed to decrypt credential '{key}': {exc}")
        except Exception as exc:
            print(f"Database error in ConnectWise connector: {exc}")
            raise

    def _get_required_value(self, key: str, source: Dict[str, Any], source_name: str) -> str:
        value = source.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"Missing required {source_name} value: '{key}'")
        return str(value).strip()

    def _build_basic_auth_token(self) -> str:
        company_id = self._get_required_value("company_id", self.metadata, "metadata")
        public_api_key = self._get_required_value("public_api_key", self.credentials, "credential")
        private_api_key = self._get_required_value("private_api_key", self.credentials, "credential")

        raw = f"{company_id}+{public_api_key}:{private_api_key}"
        encoded = base64.b64encode(raw.encode("utf-8")).decode("utf-8")
        return f"Basic {encoded}"

    def get_base_url(self) -> str:
        hostname = self.metadata.get("hostname") or self.metadata.get("site") or self.metadata.get("base_url")
        if not hostname:
            raise ValueError("Missing ConnectWise hostname in integration metadata.")

        hostname = str(hostname).strip()
        if hostname.startswith("http://") or hostname.startswith("https://"):
            root = hostname.rstrip("/")
        else:
            root = f"https://{hostname.rstrip('/')}"

        if "/v4_6_release/apis/3.0" in root:
            return root
        return f"{root}/v4_6_release/apis/3.0"

    def get_session(self) -> requests.Session:
        client_id = self.credentials.get("client_id") or self.metadata.get("client_id")

        session = requests.Session()
        session.headers.update({
            "Authorization": self._build_basic_auth_token(),
            "Accept": "application/json",
            "Content-Type": "application/json"
        })

        if client_id and str(client_id).strip():
            session.headers["clientId"] = str(client_id).strip()

        api_member_id = self.credentials.get("api_member_id")
        api_member_identifier = self.credentials.get("api_member_identifier")
        if api_member_id and str(api_member_id).strip():
            session.headers["x-cw-api-member-id"] = str(api_member_id).strip()
        if api_member_identifier and str(api_member_identifier).strip():
            session.headers["x-cw-api-member-identifier"] = str(api_member_identifier).strip()

        session.base_url = self.get_base_url()
        return session


if __name__ == "__main__":
    connector = ConnectWiseConnector()
    session = connector.get_session()
    response = session.get(f"{session.base_url}/company/companies", params={"page": 1, "pageSize": 1})
    print(response.status_code)
    print(response.text[:500])
