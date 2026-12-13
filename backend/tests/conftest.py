from __future__ import annotations

import os
import tempfile
from pathlib import Path

TEST_DB = Path(tempfile.gettempdir()) / "chess_intelligence_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256-signing"
os.environ["STOCKFISH_PATH"] = str(Path("stockfish/stockfish.exe").resolve())
os.environ["WARM_MODELS"] = "false"

import pytest
from fastapi.testclient import TestClient

from backend.database.session import engine
from backend.main import app
from backend.models.models import Base


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    for suffix in ("", "-journal", "-wal", "-shm"):
        db_path = Path(f"{TEST_DB}{suffix}")
        if db_path.exists():
            try:
                db_path.unlink()
            except OSError:
                pass


@pytest.fixture()
def auth_headers(client):
    response = client.post("/api/auth/guest")
    assert response.status_code == 201
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def user_payload(client, auth_headers):
    response = client.get("/api/auth/profile", headers=auth_headers)
    assert response.status_code == 200
    return response.json()
