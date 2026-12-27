"""Task Service: owns tasks and their statistics."""
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import case, func, select, text
from sqlalchemy.exc import OperationalError, TimeoutError as PoolTimeout
from sqlalchemy.orm import Session

from . import observability, user_client
from .config import APP_VERSION, SERVICE_NAME
from .database import get_session
from .models import Task
from .schemas import Status, StatusWrite, TaskRead, TaskStats, TaskWrite

app = FastAPI(
    title="TaskFlow Task Service",
    version=APP_VERSION,
    docs_url="/api/tasks/docs",
    openapi_url="/api/tasks/openapi.json",
    redoc_url=None,
)
observability.install(app)

Db = Annotated[Session, Depends(get_session)]
TaskId = Annotated[int, Path(ge=1, le=2_147_483_647)]


@app.exception_handler(OperationalError)
@app.exception_handler(PoolTimeout)
def database_unavailable(_: Request, exc: Exception) -> JSONResponse:
    observability.logger.error("database error: %s", type(exc).__name__)
    return JSONResponse({"detail": "The database is unavailable. Try again shortly."}, 503)


def find_task(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(404, f"Task {task_id} was not found")
    return task


@app.get("/health", tags=["health"])
def health() -> dict:
    """Liveness: the process is running. Does not touch the database."""
    return {"status": "ok", "service": SERVICE_NAME, "version": APP_VERSION}


@app.get("/ready", tags=["health"])
def ready(db: Db) -> dict:
    """Readiness: the database answers, so this pod can take traffic."""
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}


@app.get("/api/tasks/stats", response_model=TaskStats, tags=["tasks"])
def task_stats(db: Db):
    def count_status(value: str):
        return func.count(case((Task.status == value, 1)))

    total, todo, in_progress, done, overdue = db.execute(
        select(
            func.count(Task.id),
            count_status("todo"),
            count_status("in_progress"),
            count_status("done"),
            func.count(case(((Task.due_date < date.today()) & (Task.status != "done"), 1))),
        )
    ).one()
    return TaskStats(
        total=total,
        todo=todo,
        in_progress=in_progress,
        done=done,
        overdue=overdue,
        completion_percent=round(100 * done / total, 1) if total else 0.0,
    )


@app.get("/api/tasks", response_model=list[TaskRead], tags=["tasks"])
def list_tasks(
    db: Db,
    status: Status | None = None,
    assigned_user_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    """Newest tasks first."""
    query = select(Task).order_by(Task.id.desc()).limit(limit)
    if status:
        query = query.where(Task.status == status)
    if assigned_user_id is not None:
        query = query.where(Task.assigned_user_id == assigned_user_id)
    return db.scalars(query).all()


@app.post("/api/tasks", response_model=TaskRead, status_code=201, tags=["tasks"])
def create_task(body: TaskWrite, db: Db):
    if body.assigned_user_id is not None:
        user_client.ensure_user_exists(body.assigned_user_id)
    task = Task(**body.model_dump())
    db.add(task)
    db.commit()
    return task


@app.get("/api/tasks/{task_id}", response_model=TaskRead, tags=["tasks"])
def get_task(task_id: TaskId, db: Db):
    return find_task(db, task_id)


@app.put("/api/tasks/{task_id}", response_model=TaskRead, tags=["tasks"])
def update_task(task_id: TaskId, body: TaskWrite, db: Db):
    task = find_task(db, task_id)
    if body.assigned_user_id is not None and body.assigned_user_id != task.assigned_user_id:
        user_client.ensure_user_exists(body.assigned_user_id)
    for field, value in body.model_dump().items():
        setattr(task, field, value)
    db.commit()
    return task


@app.patch("/api/tasks/{task_id}/status", response_model=TaskRead, tags=["tasks"])
def update_status(task_id: TaskId, body: StatusWrite, db: Db):
    task = find_task(db, task_id)
    task.status = body.status
    db.commit()
    return task


@app.delete("/api/tasks/{task_id}", status_code=204, tags=["tasks"])
def delete_task(task_id: TaskId, db: Db) -> Response:
    db.delete(find_task(db, task_id))
    db.commit()
    return Response(status_code=204)
