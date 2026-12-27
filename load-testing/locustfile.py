"""TaskFlow workload. Start it with scripts/load-test.sh.

LOAD_PROFILE=normal     users pause 1-3 s between actions
LOAD_PROFILE=increased  users pause 0.1-0.5 s, which pushes CPU up

Each simulated user deletes the tasks it created, so the database stays small.
"""
import os
import random

from locust import HttpUser, between, task

PAUSE = {"normal": between(1, 3), "increased": between(0.1, 0.5)}
PROFILE = os.getenv("LOAD_PROFILE", "normal")
if PROFILE not in PAUSE:
    raise SystemExit(f"LOAD_PROFILE must be one of {', '.join(PAUSE)}")


class TaskFlowUser(HttpUser):
    wait_time = PAUSE[PROFILE]

    def on_start(self):
        self.my_tasks = []
        response = self.client.get("/api/users")
        self.user_ids = [user["id"] for user in response.json()] if response.ok else []

    def on_stop(self):
        while self.my_tasks:
            self.remove(self.my_tasks.pop())

    def remove(self, task_id):
        self.client.delete(f"/api/tasks/{task_id}", name="/api/tasks/[id]")

    @task(5)
    def list_tasks(self):
        self.client.get("/api/tasks?limit=50", name="/api/tasks")

    @task(3)
    def statistics(self):
        self.client.get("/api/tasks/stats")

    @task(2)
    def create_task(self):
        body = {"title": f"load-test {random.randint(1, 99999)}", "priority": random.choice(["low", "medium", "high"])}
        if self.user_ids:  # makes Task Service call User Service
            body["assigned_user_id"] = random.choice(self.user_ids)
        response = self.client.post("/api/tasks", json=body)
        if response.status_code == 201:
            self.my_tasks.append(response.json()["id"])
        if len(self.my_tasks) > 5:
            self.remove(self.my_tasks.pop(0))

    @task(2)
    def change_status(self):
        if self.my_tasks:
            self.client.patch(
                f"/api/tasks/{random.choice(self.my_tasks)}/status",
                json={"status": random.choice(["todo", "in_progress", "done"])},
                name="/api/tasks/[id]/status",
            )

    @task(1)
    def open_page(self):
        self.client.get("/")
