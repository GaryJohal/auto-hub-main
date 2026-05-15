import os
import sys
import unittest

# Ensure the app package can be imported from the test location.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../app')))

from app.integrations.nable.connector import NableConnector
import app.integrations.nable.tools as nable_tools
from app.services.data_sources.router import router as data_sources_router
from fastapi import APIRouter


class TestNableImports(unittest.TestCase):
    def test_connector_imports_successfully(self):
        connector = NableConnector()
        self.assertEqual(connector.integration_name, 'nable_ncentral')
        self.assertTrue(hasattr(connector, 'authenticate'))
        self.assertTrue(hasattr(connector, 'refresh_access_token'))
        self.assertTrue(hasattr(connector, 'get_session'))

    def test_tools_functions_are_defined(self):
        self.assertTrue(callable(nable_tools.get_customers))
        self.assertTrue(callable(nable_tools.get_clients))
        self.assertTrue(callable(nable_tools.get_devices))
        self.assertTrue(callable(nable_tools.get_users))

    def test_data_sources_router_is_available(self):
        self.assertIsInstance(data_sources_router, APIRouter)


if __name__ == '__main__':
    unittest.main()
