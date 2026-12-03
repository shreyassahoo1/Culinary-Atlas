"""Tests run against a throw-away database `culinary_atlas_test` built from the real workbook.
They never touch your real `culinary_atlas` database."""
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT / "database"))

import db_tools  # noqa: E402

TEST_DB = "culinary_atlas_test"
db_tools.load_env()
os.environ["DB_NAME"] = TEST_DB
os.environ.setdefault("SECRET_KEY", "pytest-secret-key-0123456789abcdef")


@pytest.fixture(scope="session")
def admin():
    c = db_tools.cfg(TEST_DB)
    assert c["db"].endswith("_test"), "refusing to reset a non-test database"
    db_tools.drop_database(c)
    db_tools.setup(c, quiet=True)
    db_tools.import_dataset(c)
    conn = db_tools.admin_connect(c)
    yield conn
    conn.close()
    db_tools.drop_database(c)


@pytest.fixture(scope="session")
def app(admin):
    import database
    database.reset_pool()
    from app import create_app
    return create_app()


@pytest.fixture()
def client(app):
    return app.test_client()


def rows(conn, sql, params=()):
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    out = cur.fetchall()
    cur.close()
    return out
