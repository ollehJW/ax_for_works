"""SSO callback hosting must not grant an AX session or expose other paths."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient
from backend.main import create_app


class GSSOHostingTests(unittest.TestCase):
    def test_callback_refresh_and_scoped_csp(self):
        with TemporaryDirectory() as temp:
            dist = Path(temp)
            (dist / 'index.html').write_text('<html>SSO test build</html>')
            client = TestClient(create_app(dist_path=dist))
            for path in ['/sso-check', '/nssoagent/login', '/nssoagent/default', '/nssoagent/tfa', '/nssoagent/dup']:
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.text, '<html>SSO test build</html>')
                    self.assertEqual(response.headers['cache-control'], 'no-store')
                    self.assertEqual(response.headers['referrer-policy'], 'no-referrer')
                    self.assertIn("connect-src 'self' https://gsso.wia.co.kr", response.headers['content-security-policy'])
                    self.assertNotIn('set-cookie', response.headers)
            self.assertNotIn('gsso.wia.co.kr', client.get('/login').headers['content-security-policy'])
            for path in ['/gsso/agentconfig.xml', '/.env', '/backend/auth.py', '/api/nonexistent']:
                self.assertEqual(client.get(path).status_code, 404)
            self.assertEqual(client.get('/api/agents').status_code, 401)
            self.assertEqual(client.get('/api/auth/me', headers={'NSSO-CODE': 'fake', 'NSSO-TOKEN': 'fake'}).status_code, 401)


if __name__ == '__main__':
    unittest.main()
