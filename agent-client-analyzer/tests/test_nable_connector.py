import os
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../app')))

from app.integrations.nable.connector import NableConnector


class TestNableConnectorAuthFlow(unittest.TestCase):
    def setUp(self):
        self.base_url = 'https://nc.example.com'
        self.jwt_token = 'jwt-api-token'

    @patch('app.integrations.nable.connector.requests.post')
    def test_authenticate_fetches_access_token_and_persists(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'access_token': 'access-xyz',
            'refresh_token': 'refresh-xyz',
            'expires_in': 3600,
            'refresh_expires_in': 86400
        }
        mock_post.return_value = mock_response

        with patch.object(NableConnector, '_load_config', return_value=None):
            connector = NableConnector()
            connector.metadata = {'server_url': self.base_url}
            connector.jwt_token = self.jwt_token
            connector.access_token = None
            connector.refresh_token = None

            persisted = {}

            def fake_persist_tokens(data):
                persisted.update(data)
                connector.access_token = data['access_token']
                connector.refresh_token = data['refresh_token']

            with patch.object(NableConnector, '_persist_tokens', side_effect=fake_persist_tokens) as mock_persist:
                token = connector.authenticate()

        self.assertEqual(token, 'access-xyz')
        mock_post.assert_called_once()
        self.assertIn('access_token', persisted)
        self.assertEqual(persisted['refresh_token'], 'refresh-xyz')
        mock_persist.assert_called_once()

    @patch('app.integrations.nable.connector.requests.post')
    def test_refresh_access_token_uses_refresh_endpoint(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'access_token': 'refreshed-access',
            'refresh_token': 'refreshed-refresh',
            'expires_in': 3600,
            'refresh_expires_in': 86400
        }
        mock_post.return_value = mock_response

        with patch.object(NableConnector, '_load_config', return_value=None):
            connector = NableConnector()
            connector.metadata = {'server_url': self.base_url}
            connector.refresh_token = 'refresh-xyz'
            connector.access_token = 'old-access'

            persisted = {}

            def fake_persist_tokens(data):
                persisted.update(data)
                connector.access_token = data['access_token']
                connector.refresh_token = data['refresh_token']

            with patch.object(NableConnector, '_persist_tokens', side_effect=fake_persist_tokens) as mock_persist:
                result = connector.refresh_access_token()

        self.assertEqual(result, 'refreshed-access')
        mock_post.assert_called_once()
        self.assertEqual(persisted['access_token'], 'refreshed-access')
        self.assertEqual(persisted['refresh_token'], 'refreshed-refresh')
        mock_persist.assert_called_once()

    @patch.object(NableConnector, 'authenticate')
    def test_get_session_invokes_authenticate_when_needed(self, mock_authenticate):
        with patch.object(NableConnector, '_load_config', return_value=None):
            connector = NableConnector()
            connector.metadata = {'server_url': self.base_url}
            connector.access_token = None
            connector.refresh_token = None

            mock_authenticate.return_value = 'access-abc'
            session = connector.get_session()

        self.assertTrue(mock_authenticate.called)
        self.assertEqual(session.headers['Authorization'], 'Bearer access-abc')
        self.assertEqual(session.base_url, f'{self.base_url}/api')


if __name__ == '__main__':
    unittest.main()
