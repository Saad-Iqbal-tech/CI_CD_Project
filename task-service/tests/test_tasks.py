from datetime import date, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.database import get_session
from app.main import app
from app.models import Task


def create(client, **fields):
    response = client.post("/api/tasks", json={"title": "Write report", **fields})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_task_is_stored_in_database(client, db):
    task = create(client, description="Chapter 1", priority="high", due_date="2030-01-31")
    stored = db.get(Task, task["id"])
    assert (stored.title, stored.description) == ("Write report", "Chapter 1")
    assert (stored.priority, stored.status) == ("high", "todo")
    assert stored.due_date == date(2030, 1, 31)


def test_list_is_newest_first_and_can_be_filtered(client):
    first = create(client, title="First")
    second = create(client, title="Second", status="done")
    assert [t["id"] for t in client.get("/api/tasks").json()] == [second["id"], first["id"]]
    assert [t["id"] for t in client.get("/api/tasks?status=done").json()] == [second["id"]]
    assert len(client.get("/api/tasks?limit=1").json()) == 1


def test_get_task(client):
    task = create(client)
    assert client.get(f"/api/tasks/{task['id']}").json() == task


def test_update_task(client, db):
    task = create(client)
    response = client.put(
        f"/api/tasks/{task['id']}", json={"title": "Final report", "priority": "low", "status": "in_progress"}
    )
    assert response.status_code == 200
    stored = db.get(Task, task["id"])
    assert (stored.title, stored.priority, stored.status) == ("Final report", "low", "in_progress")


def test_update_status_only_changes_status(client):
    task = create(client, description="Keep me")
    updated = client.patch(f"/api/tasks/{task['id']}/status", json={"status": "done"}).json()
    assert (updated["status"], updated["description"]) == ("done", "Keep me")


def test_delete_task(client, db):
    task = create(client)
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert client.get(f"/api/tasks/{task['id']}").status_code == 404
    assert db.get(Task, task["id"]) is None


def test_statistics(client):
    yesterday = str(date.today() - timedelta(days=1))
    create(client, due_date=yesterday)
    create(client, status="in_progress")
    create(client, status="done", due_date=yesterday)  # finished, so not overdue
    assert client.get("/api/tasks/stats").json() == {
        "total": 3, "todo": 1, "in_progress": 1, "done": 1, "overdue": 1, "completion_percent": 33.3,
    }


def test_statistics_without_tasks(client):
    stats = client.get("/api/tasks/stats").json()
    assert (stats["total"], stats["completion_percent"]) == (0, 0.0)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "ok", "status": "unknown"},
        {"title": "ok", "priority": "urgent"},
        {"title": "ok", "due_date": "not-a-date"},
        {"title": "ok", "assigned_user_id": 0},
    ],
)
def test_invalid_task_is_rejected(client, body):
    assert client.post("/api/tasks", json=body).status_code == 422
    assert client.get("/api/tasks").json() == []


def test_unknown_task_returns_404(client):
    assert client.get("/api/tasks/999").status_code == 404
    assert client.put("/api/tasks/999", json={"title": "x"}).status_code == 404
    assert client.patch("/api/tasks/999/status", json={"status": "done"}).status_code == 404
    assert client.delete("/api/tasks/999").status_code == 404


def test_health_ready_and_metrics(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json()["database"] == "ok"
    client.get("/api/tasks/12345")
    metrics = client.get("/metrics").text
    assert 'path="/api/tasks/{task_id}",service="task-service",status="404"' in metrics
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
