from fastapi.testclient import TestClient

from app.main import app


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
