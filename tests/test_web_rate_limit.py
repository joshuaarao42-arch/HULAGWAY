import importlib.util
import unittest
from pathlib import Path
from unittest import mock

try:
    import flask  # noqa: F401
    import psycopg2  # noqa: F401
except ImportError:
    flask = None

WEB_APP = Path(__file__).resolve().parents[1] / "web" / "app.py"


def load_web(row):
    """Load the web app with a stand-in database whose queries return `row`."""
    spec = importlib.util.spec_from_file_location("hulagway_web", WEB_APP)
    web = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(web)
    web.SCHEMA_READY = True
    web.app.config["SESSION_COOKIE_SECURE"] = False
    conn = mock.MagicMock()
    conn.__enter__.return_value = conn
    conn.cursor.return_value.__enter__.return_value.fetchone.return_value = row
    web.db = lambda: conn
    return web


@unittest.skipIf(flask is None, "needs web/requirements.txt")
class RateLimitTests(unittest.TestCase):
    CREDENTIALS = {"username": "joshua", "password": "long-password-1"}

    def test_too_many_attempts_are_refused(self):
        client = load_web((31,)).app.test_client()
        for path in ("/api/login", "/api/signup"):
            with self.subTest(path=path):
                response = client.post(path, json=self.CREDENTIALS)
                self.assertEqual(response.status_code, 429)
                self.assertIn("Too many", response.get_json()["error"])

    def test_the_vercel_address_header_is_only_trusted_on_vercel(self):
        web = load_web(None)
        for on_vercel, expected in (("1", "203.0.113.5"), ("", "127.0.0.1")):
            with self.subTest(on_vercel=on_vercel), mock.patch.dict(web.os.environ, {"VERCEL": on_vercel}):
                with web.app.test_request_context(headers={"x-vercel-forwarded-for": "203.0.113.5"},
                                                  environ_base={"REMOTE_ADDR": "127.0.0.1"}):
                    self.assertEqual(web.client_ip(), expected)


if __name__ == "__main__":
    unittest.main()
