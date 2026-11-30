import unittest
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request

from backend.connections.routes import connection


class ConnectionEntryTests(unittest.TestCase):
    def setUp(self):
        self.request = Request({'type': 'http'})
        database = self.enterContext(patch('backend.connections.routes.database'))
        self.result = database.return_value.__enter__.return_value.execute.return_value
        self.enterContext(patch('backend.connections.routes.decrypt_token', return_value='test'))
        self.profile = self.enterContext(patch('backend.connections.routes.current_profile'))

    def test_missing_and_expired_connection(self):
        self.profile.return_value = None
        for row, state in [(None, 'missing'), ({'token': b'saved'}, 'invalid')]:
            self.result.fetchone.return_value = row
            for admin in (True, False):
                self.request.state.is_admin = admin
                self.assertEqual(connection(self.request, 'user')['state'], 'admin_workspace' if admin else state)

    def test_provider_unavailable(self):
        self.result.fetchone.return_value = {'token': b'saved'}
        self.profile.side_effect = HTTPException(503, 'unavailable')
        self.request.state.is_admin = True
        self.assertEqual(connection(self.request, 'user')['state'], 'admin_workspace')
        self.request.state.is_admin = False
        with self.assertRaises(HTTPException):
            connection(self.request, 'user')

    def test_connected_admin_retains_personal_workspace(self):
        self.request.state.is_admin = True
        self.profile.return_value = ('key', 'name')
        self.result.fetchone.side_effect = [{'token': b'saved'}, {'display_name':'name', 'connected_date':1, 'last_verified_at':2}]
        self.result.fetchall.return_value = []
        self.assertEqual(connection(self.request, 'user')['state'], 'connected')
