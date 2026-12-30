import importlib.util
import io
import unittest
from pathlib import Path
from unittest import mock

try:
    import flask  # noqa: F401
    import psycopg2  # noqa: F401
except ImportError:
    flask = None

from PIL import Image

WEB_APP = Path(__file__).resolve().parents[1] / "web" / "app.py"


@unittest.skipIf(flask is None, "needs web/requirements.txt")
class SessionAfterRefreshTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("hulagway_web", WEB_APP)
        self.web = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.web)
        self.web.SCHEMA_READY = True
        self.web.app.config["SESSION_COOKIE_SECURE"] = False
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.cursor.return_value.__enter__.return_value.fetchone.return_value = ("joshua",)
        self.web.db = lambda: conn
        self.client = self.web.app.test_client()

    def sign_in(self, **extra):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session.update(extra)

    def process(self, token):
        image = io.BytesIO()
        Image.new("RGB", (8, 8)).save(image, "PNG")
        image.seek(0)
        return self.client.post("/api/process", data={"images": (image, "a.png")},
                                headers={"X-CSRF-Token": token})

    def test_token_returned_after_refresh_can_process_images(self):
        self.sign_in(csrf="existing-token")
        token = self.client.get("/api/me").get_json()["csrf"]
        self.assertEqual(token, "existing-token")
        self.assertEqual(self.process(token).status_code, 200)

    def test_session_without_a_token_gets_one(self):
        self.sign_in()
        token = self.client.get("/api/me").get_json()["csrf"]
        self.assertTrue(token)
        self.assertEqual(self.process(token).status_code, 200)

    def test_wrong_token_is_still_rejected(self):
        self.sign_in(csrf="existing-token")
        self.assertEqual(self.process("wrong").status_code, 403)

    def test_signed_out_visitors_get_no_token(self):
        self.assertEqual(self.client.get("/api/me").get_json(), {"authenticated": False})


if __name__ == "__main__":
    unittest.main()
