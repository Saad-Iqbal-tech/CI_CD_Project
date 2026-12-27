"""User Service: owns user records and answers "does this user exist?"."""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError, TimeoutError as PoolTimeout
from sqlalchemy.orm import Session

from . import observability
from .config import APP_VERSION, SERVICE_NAME
from .database import get_session
from .models import User
from .schemas import UserRead, UserWrite

app = FastAPI(
    title="TaskFlow User Service",
    version=APP_VERSION,
    docs_url="/api/users/docs",
    openapi_url="/api/users/openapi.json",
    redoc_url=None,
)
observability.install(app)

Db = Annotated[Session, Depends(get_session)]
UserId = Annotated[int, Path(ge=1, le=2_147_483_647)]


@app.exception_handler(OperationalError)
@app.exception_handler(PoolTimeout)
def database_unavailable(_: Request, exc: Exception) -> JSONResponse:
    observability.logger.error("database error: %s", type(exc).__name__)
    return JSONResponse({"detail": "The database is unavailable. Try again shortly."}, 503)


def find_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, f"User {user_id} was not found")
    return user


def save(db: Session, user: User) -> User:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another user already has this email address") from None
    return user


@app.get("/health", tags=["health"])
def health() -> dict:
    """Liveness: the process is running. Does not touch the database."""
    return {"status": "ok", "service": SERVICE_NAME, "version": APP_VERSION}


@app.get("/ready", tags=["health"])
def ready(db: Db) -> dict:
    """Readiness: the database answers, so this pod can take traffic."""
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}


@app.get("/api/users", response_model=list[UserRead], tags=["users"])
def list_users(db: Db):
    return db.scalars(select(User).order_by(User.name, User.id)).all()


@app.post("/api/users", response_model=UserRead, status_code=201, tags=["users"])
def create_user(body: UserWrite, db: Db):
    user = User(**body.model_dump())
    db.add(user)
    return save(db, user)


@app.get("/api/users/{user_id}", response_model=UserRead, tags=["users"])
def get_user(user_id: UserId, db: Db):
    """Task Service calls this to validate the user a task is assigned to."""
    return find_user(db, user_id)


@app.put("/api/users/{user_id}", response_model=UserRead, tags=["users"])
def update_user(user_id: UserId, body: UserWrite, db: Db):
    user = find_user(db, user_id)
    for field, value in body.model_dump().items():
        setattr(user, field, value)
    return save(db, user)


@app.delete("/api/users/{user_id}", status_code=204, tags=["users"])
def delete_user(user_id: UserId, db: Db) -> Response:
    db.delete(find_user(db, user_id))
    db.commit()
    return Response(status_code=204)
