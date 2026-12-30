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
class InspectFormatTests(unittest.TestCase):
    def test_reports_the_real_format_even_if_the_extension_is_wrong(self):
        client = load_web(None).app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = 1
        for fmt in ("PNG", "JPEG", "WEBP", "BMP", "TIFF"):
            with self.subTest(format=fmt):
                data = io.BytesIO()
                Image.new("RGB", (8, 8)).save(data, fmt)
                data.seek(0)
                response = client.post("/api/inspect", data={"image": (data, "picture.png")})
                self.assertEqual(response.get_json()["format"], fmt)


if __name__ == "__main__":
    unittest.main()
