from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.core.security import account
from backend.main import app


class AdminAuthorizationTests(TestCase):
    def test_all_admin_endpoints_require_platform_admin(self):
        from fastapi import Request
        def session(request: Request):
            request.state.is_admin = False
            return "ordinary"

        with TestClient(app) as client, patch.dict(app.dependency_overrides, {account:session}):
            for endpoint in ('overview','work','tokens','templates'):
                response = client.post('/api/admin/' + endpoint, json={'start':'2026-12-01','end':'2026-12-01'},
                                       headers={'X-Studio-Request':'1'})
                self.assertEqual(response.status_code, 403)

    def test_anonymous_requests_are_rejected(self):
        with TestClient(app) as client:
            response = client.post('/api/admin/overview',json={'start':'2026-12-01','end':'2026-12-01'},
                                   headers={'X-Studio-Request':'1'})
            self.assertEqual(response.status_code, 401)
