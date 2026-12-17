from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.v1.rooms import get_room_service
from app.core.database import get_db
from app.main import app


class FailingDatabaseSession:
    def execute(self, *args, **kwargs):
        raise OperationalError(
            "SELECT * FROM rooms",
            {},
            Exception(
                "FATAL: password authentication failed postgresql://stillroom:stillroom_dev_password@localhost:5433/stillroom"
            ),
        )

    def scalars(self, *args, **kwargs):
        return self.execute()

    def scalar(self, *args, **kwargs):
        return self.execute()

    def rollback(self):
        return None


def test_malformed_json_returns_400_with_standardized_error():
    client = TestClient(app)

    response = client.patch(
        "/api/v1/tasks/1/assign",
        content=b"{bad json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "MALFORMED_JSON"
    assert isinstance(body["error"]["message"], str)
    assert isinstance(body["error"]["details"], list)


def test_missing_required_field_returns_422_with_standardized_error():
    client = TestClient(app)

    response = client.patch("/api/v1/tasks/1/assign", json={})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(body["error"]["message"], str)
    assert len(body["error"]["details"]) >= 1


def test_invalid_field_types_return_422_with_standardized_error():
    client = TestClient(app)

    for payload in [{"cleaner_id": "abc"}, {"cleaner_id": True}, {"cleaner_id": -3}]:
        response = client.patch("/api/v1/tasks/1/assign", json=payload)

        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert len(body["error"]["details"]) >= 1


def test_invalid_path_parameters_return_422_with_standardized_error():
    client = TestClient(app)
    cases = [
        ("GET", "/api/v1/rooms/not-an-int"),
        ("GET", "/api/v1/rooms/0"),
        ("POST", "/api/v1/rooms/-1/checkout"),
        ("PATCH", "/api/v1/tasks/0/assign"),
        ("POST", "/api/v1/tasks/not-an-int/complete"),
    ]

    for method, path in cases:
        response = client.request(method, path, json={"cleaner_id": 1})

        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert len(body["error"]["details"]) >= 1


def test_unknown_route_and_wrong_method_return_standardized_error():
    client = TestClient(app)

    not_found = client.get("/api/v1/unknown")
    method_not_allowed = client.delete("/api/v1/rooms")

    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "NOT_FOUND"
    assert not_found.json()["error"]["details"] == []
    assert method_not_allowed.status_code == 405
    assert method_not_allowed.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert method_not_allowed.json()["error"]["details"] == []


def test_database_operational_error_returns_503_without_leaking_secrets():
    def override_get_db() -> Generator[FailingDatabaseSession, None, None]:
        yield FailingDatabaseSession()

    endpoints = [
        ("GET", "/api/v1/rooms", None),
        ("GET", "/api/v1/rooms/1", None),
        ("POST", "/api/v1/rooms/1/checkout", None),
        ("GET", "/api/v1/cleaners", None),
        ("POST", "/api/v1/tasks", {"room_id": 1}),
        ("PATCH", "/api/v1/tasks/1/assign", {"cleaner_id": 1}),
        ("POST", "/api/v1/tasks/1/complete", None),
    ]

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        for method, path, payload in endpoints:
            response = client.request(method, path, json=payload)

            assert response.status_code == 503
            assert response.json() == {
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "Database service is temporarily unavailable.",
                    "details": [],
                }
            }
            for secret in ("stillroom_dev_password", "SELECT", "postgresql", "Traceback"):
                assert secret not in response.text
    finally:
        app.dependency_overrides.clear()


def test_health_endpoint_returns_503_without_secrets_when_postgresql_unavailable():
    def override_get_db() -> Generator[FailingDatabaseSession, None, None]:
        yield FailingDatabaseSession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "disconnected"}
    for secret in ("stillroom_dev_password", "SELECT", "postgresql", "Traceback"):
        assert secret not in response.text


def test_unexpected_internal_error_returns_500_without_leaking_stack_trace():
    def failing_room_service():
        raise RuntimeError("secret internal connection token")

    app.dependency_overrides[get_room_service] = failing_room_service
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/api/v1/rooms")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred.",
            "details": [],
        }
    }
    for secret in ("secret", "RuntimeError", "Traceback"):
        assert secret not in response.text


def test_openapi_schema_documents_all_endpoints_and_error_responses():
    client = TestClient(app)
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    paths = schema["paths"]
    expected_paths = {
        "/api/v1/health",
        "/api/v1/rooms",
        "/api/v1/rooms/{room_id}",
        "/api/v1/rooms/{room_id}/checkout",
        "/api/v1/cleaners",
        "/api/v1/tasks/{task_id}/assign",
        "/api/v1/tasks/{task_id}/complete",
    }
    assert expected_paths.issubset(set(paths.keys()))
    assert "ErrorResponse" in schema["components"]["schemas"]
    assert "503" in paths["/api/v1/health"]["get"]["responses"]
    assert "404" in paths["/api/v1/rooms/{room_id}"]["get"]["responses"]
    assert "409" in paths["/api/v1/rooms/{room_id}/checkout"]["post"]["responses"]
    assert "400" in paths["/api/v1/tasks/{task_id}/assign"]["patch"]["responses"]
    assert "409" in paths["/api/v1/tasks/{task_id}/assign"]["patch"]["responses"]
    assert "409" in paths["/api/v1/tasks/{task_id}/complete"]["post"]["responses"]
