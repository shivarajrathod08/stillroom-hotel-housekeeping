from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_db
from app.main import app


class ConnectedSession:
    def execute(self, statement):
        return 1


class DisconnectedSession:
    def execute(self, statement):
        raise SQLAlchemyError("connection refused")


def test_health_returns_ok_when_database_is_connected():
    def override_get_db():
        yield ConnectedSession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_health_returns_503_when_database_is_disconnected():
    def override_get_db():
        yield DisconnectedSession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "disconnected"}


def test_health_connects_to_real_postgresql_database():
    app.dependency_overrides.clear()
    client = TestClient(app)
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}

