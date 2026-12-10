from __future__ import annotations

import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_chess_intelligence.db"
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
    db_path = Path("test_chess_intelligence.db")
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
