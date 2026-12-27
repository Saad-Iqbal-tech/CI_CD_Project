from datetime import date, datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

Status = Literal["todo", "in_progress", "done"]
Priority = Literal["low", "medium", "high"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def to_utc(value: datetime) -> datetime:
    """Always report UTC, whatever time zone the database session uses."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(to_utc)]


class TaskWrite(BaseModel):
    """Body for creating a task or replacing its details."""

    title: Title
    description: str = Field(default="", max_length=5000)
    status: Status = "todo"
    priority: Priority = "medium"
    due_date: date | None = None
    assigned_user_id: int | None = Field(default=None, ge=1, le=2_147_483_647)


class StatusWrite(BaseModel):
    status: Status


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: Status
    priority: Priority
    due_date: date | None
    assigned_user_id: int | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class TaskStats(BaseModel):
    total: int
    todo: int
    in_progress: int
    done: int
    overdue: int
    completion_percent: float
