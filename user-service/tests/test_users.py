import pytest
from sqlalchemy.exc import OperationalError

from app.database import get_session
from app.main import app
from app.models import User

ALI = {"name": "Ali Khan", "email": "ali@example.com", "role": "Developer"}


def test_create_user_is_stored_in_database(client, db):
    response = client.post("/api/users", json=ALI)
    assert response.status_code == 201
    stored = db.get(User, response.json()["id"])
    assert (stored.name, stored.email, stored.role) == ("Ali Khan", "ali@example.com", "Developer")


def test_role_defaults_and_email_is_normalised(client):
    body = client.post("/api/users", json={"name": " Sara ", "email": "Sara@Example.com"}).json()
    assert (body["name"], body["email"], body["role"]) == ("Sara", "sara@example.com", "Member")


def test_list_and_get_user(client):
    created = client.post("/api/users", json=ALI).json()
    assert client.get("/api/users").json() == [created]
    assert client.get(f"/api/users/{created['id']}").json() == created


def test_update_user(client, db):
    user_id = client.post("/api/users", json=ALI).json()["id"]
    response = client.put(f"/api/users/{user_id}", json={**ALI, "name": "Ali Raza", "role": "Lead"})
    assert response.status_code == 200
    stored = db.get(User, user_id)
    assert (stored.name, stored.role) == ("Ali Raza", "Lead")


def test_delete_user(client, db):
    user_id = client.post("/api/users", json=ALI).json()["id"]
    assert client.delete(f"/api/users/{user_id}").status_code == 204
    assert client.get(f"/api/users/{user_id}").status_code == 404
    assert db.get(User, user_id) is None


def test_duplicate_email_is_rejected_on_create_and_update(client):
    client.post("/api/users", json=ALI)
    assert client.post("/api/users", json=ALI).status_code == 409
    other = client.post("/api/users", json={**ALI, "email": "other@example.com"}).json()
    assert client.put(f"/api/users/{other['id']}", json=ALI).status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": "No email"},
        {"name": "", "email": "a@example.com"},
        {"name": "   ", "email": "a@example.com"},
        {"name": "Bad email", "email": "not-an-email"},
    ],
)
def test_invalid_user_is_rejected(client, body):
    assert client.post("/api/users", json=body).status_code == 422
    assert client.get("/api/users").json() == []


def test_unknown_user_returns_404(client):
    assert client.get("/api/users/999").status_code == 404
    assert client.put("/api/users/999", json=ALI).status_code == 404
    assert client.delete("/api/users/999").status_code == 404


def test_health_ready_and_metrics(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json()["database"] == "ok"
    client.get("/api/users/12345")
    metrics = client.get("/metrics").text
    assert 'path="/api/users/{user_id}",service="user-service",status="404"' in metrics
    assert "http_request_duration_seconds_bucket" in metrics


def test_database_failure_returns_503(client):
    class BrokenSession:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app.dependency_overrides[get_session] = lambda: BrokenSession()
    try:
        assert client.get("/ready").status_code == 503
        assert client.get("/health").status_code == 200
    finally:
        app.dependency_overrides.clear()
