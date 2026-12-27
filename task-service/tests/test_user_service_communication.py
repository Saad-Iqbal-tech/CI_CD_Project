"""Task Service must check assignees with User Service over HTTP.

httpx.MockTransport stands in for the network, so the real client code runs.
"""
import httpx
import pytest

from app import user_client


@pytest.fixture
def user_service(monkeypatch):
    """Fake User Service that knows only user 1. Records the calls it gets."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200 if request.url.path == "/api/users/1" else 404)

    use_transport(monkeypatch, handler)
    return calls


def use_transport(monkeypatch, handler):
    fake = httpx.Client(base_url="http://user-service", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(user_client, "client", fake)


def test_existing_user_is_accepted(client, user_service):
    response = client.post("/api/tasks", json={"title": "Assigned", "assigned_user_id": 1})
    assert response.status_code == 201
    assert response.json()["assigned_user_id"] == 1
    assert user_service == ["/api/users/1"]


def test_unknown_user_is_rejected_and_nothing_is_stored(client, user_service):
    response = client.post("/api/tasks", json={"title": "Assigned", "assigned_user_id": 2})
    assert response.status_code == 422
    assert response.json()["detail"] == "User 2 does not exist"
    assert client.get("/api/tasks").json() == []


def test_unassigned_task_does_not_call_user_service(client, user_service):
    assert client.post("/api/tasks", json={"title": "Nobody"}).status_code == 201
    assert user_service == []


def test_changing_the_assignee_is_validated(client, user_service):
    task = client.post("/api/tasks", json={"title": "T"}).json()
    url = f"/api/tasks/{task['id']}"
    assert client.put(url, json={"title": "T", "assigned_user_id": 2}).status_code == 422
    assert client.put(url, json={"title": "T", "assigned_user_id": 1}).status_code == 200


def test_user_service_down_returns_503(client, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("connection refused")

    use_transport(monkeypatch, refuse)
    response = client.post("/api/tasks", json={"title": "T", "assigned_user_id": 1})
    assert response.status_code == 503
    assert client.post("/api/tasks", json={"title": "Still works"}).status_code == 201


def test_user_service_error_returns_503(client, monkeypatch):
    use_transport(monkeypatch, lambda request: httpx.Response(500))
    assert client.post("/api/tasks", json={"title": "T", "assigned_user_id": 1}).status_code == 503
