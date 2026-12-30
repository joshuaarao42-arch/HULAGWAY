import importlib.util
import io
import unittest
import zipfile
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


def png():
    data = io.BytesIO()
    Image.new("RGB", (8, 8)).save(data, "PNG")
    data.seek(0)
    return data


@unittest.skipIf(flask is None, "needs web/requirements.txt")
class ZipNameTests(unittest.TestCase):
    def test_uploads_with_the_same_name_are_all_kept(self):
        client = load_web(None).app.test_client()
        with client.session_transaction() as session:
            session.update(user_id=1, csrf="token")
        names = ["photo.png", "photo.png", "PHOTO.png", "photo_hulagway.png", "other.png"]
        response = client.post("/api/process", headers={"X-CSRF-Token": "token"},
                               data={"images": [(png(), name) for name in names], "format": "PNG"})
        self.assertEqual(response.status_code, 200)
        saved = zipfile.ZipFile(io.BytesIO(response.data)).namelist()
        self.assertEqual(len({name.lower() for name in saved}), len(names))
        self.assertEqual(saved[:2], ["photo_hulagway.png", "photo_hulagway_2.png"])


if __name__ == "__main__":
    unittest.main()
