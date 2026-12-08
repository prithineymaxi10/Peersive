import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp(prefix="peersive-test-")
os.environ["PEERSIVE_DATA"] = _tmp
os.environ["PEERSIVE_SIMULATE"] = "1"
os.environ["PEERSIVE_PORT"] = "5055"

import pytest  # noqa: E402


TEST_USER, TEST_PASSWORD = "tester", "correct horse battery"


@pytest.fixture(scope="session", autouse=True)
def _db():
    """Make the account the way a first run does; that also unlocks the encrypted database for the rest of the tests."""
    from server import auth, categories, db
    auth.create_account(TEST_USER, TEST_PASSWORD)
    db.init_db()
    categories.reload_custom()
    db.set_settings({"block_grace_seconds": 0})


@pytest.fixture(scope="session")
def client(_db):
    from server.app import create_app
    app = create_app()
    app.config["TESTING"] = True
    c = app.test_client()
    r = c.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD})
    assert r.status_code == 200, r.get_data(as_text=True)
    return c


@pytest.fixture()
def anon():
    """A browser that has not signed in."""
    from server.app import create_app
    return create_app().test_client()
