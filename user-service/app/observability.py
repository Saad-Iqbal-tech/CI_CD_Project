"""Request logging and Prometheus metrics, applied to every request."""
import logging
import socket
import time

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from .config import APP_VERSION, LOG_LEVEL, SERVICE_NAME

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s " + SERVICE_NAME + " %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(SERVICE_NAME)

REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled",
    ["service", "method", "path", "status"],
)
DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["service", "method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)

HOSTNAME = socket.gethostname()
# Probes and scrapes would drown out real traffic, so they are not counted.
IGNORED_PATHS = {"/health", "/ready", "/metrics"}


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def observe(request: Request, call_next):
        if request.url.path in IGNORED_PATHS:
            return await call_next(request)

        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            # Shows which pod and version answered (load balancing, rollouts).
            response.headers["X-Served-By"] = HOSTNAME
            response.headers["X-App-Version"] = APP_VERSION
            return response
        finally:
            elapsed = time.perf_counter() - start
            # Use the route template (/api/x/{id}) so each ID is not a new series.
            route = request.scope.get("route")
            path = getattr(route, "path", "unmatched")
            REQUESTS.labels(SERVICE_NAME, request.method, path, str(status)).inc()
            DURATION.labels(SERVICE_NAME, request.method, path).observe(elapsed)
            logger.info(
                "%s %s status=%s duration_ms=%.1f",
                request.method, request.url.path, status, elapsed * 1000,
            )

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
