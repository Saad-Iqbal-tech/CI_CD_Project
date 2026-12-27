"""REST client for User Service."""
import httpx
from fastapi import HTTPException

from .config import USER_SERVICE_TIMEOUT_SECONDS, USER_SERVICE_URL
from .observability import logger

client = httpx.Client(base_url=USER_SERVICE_URL, timeout=USER_SERVICE_TIMEOUT_SECONDS)


def ensure_user_exists(user_id: int) -> None:
    """Raise 422 if the user does not exist, 503 if User Service cannot say."""
    try:
        response = client.get(f"/api/users/{user_id}")
    except httpx.HTTPError as exc:
        logger.error("user-service unreachable: %s", type(exc).__name__)
        raise HTTPException(503, "User Service is unavailable, so the assignee could not be checked") from None
    if response.status_code == 404:
        raise HTTPException(422, f"User {user_id} does not exist")
    if response.status_code != 200:
        logger.error("user-service answered %s", response.status_code)
        raise HTTPException(503, "User Service is unavailable, so the assignee could not be checked")
