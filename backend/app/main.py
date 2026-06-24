from collections import defaultdict
from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.core.config import settings
from app.core.exceptions import (
    BadRecommendationRequestError,
    ModelUnavailableError,
)
from app.core.logging_config import configure_logging
from app.core.mongo_database import check_mongo_connection, create_mongo_indexes
from app.core.postgres_database import (
    check_postgres_connection,
    create_postgres_tables,
)
from app.routers import metadata_routes, recommendation_routes


REQUEST_COUNT: dict[tuple[str, str, str], int] = defaultdict(int)
REQUEST_LATENCY_SUM: dict[tuple[str, str], float] = defaultdict(float)
REQUEST_LATENCY_COUNT: dict[tuple[str, str], int] = defaultdict(int)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    create_postgres_tables()
    create_mongo_indexes()

    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)


@app.middleware("http")
async def record_request_metrics(request: Request, call_next):
    start_time = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        path = request.url.path
        if path != "/metrics":
            elapsed = time.perf_counter() - start_time
            REQUEST_COUNT[(request.method, path, str(status_code))] += 1
            REQUEST_LATENCY_SUM[(request.method, path)] += elapsed
            REQUEST_LATENCY_COUNT[(request.method, path)] += 1


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BadRecommendationRequestError)
def bad_recommendation_request_handler(
    request: Request,
    exc: BadRecommendationRequestError,
):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


@app.exception_handler(ModelUnavailableError)
def model_unavailable_handler(
    request: Request,
    exc: ModelUnavailableError,
):
    return JSONResponse(
        status_code=503,
        content={"detail": str(exc)},
    )


app.include_router(metadata_routes.router)
app.include_router(recommendation_routes.router)
app.include_router(metadata_routes.router, prefix="/api", include_in_schema=False)
app.include_router(recommendation_routes.router, prefix="/api", include_in_schema=False)


@app.get("/api/", include_in_schema=False)
@app.get("/api", include_in_schema=False)
@app.get("/")
def root():
    return {
        "message": "PickYourPick API is running",
        "docs": "/docs",
        "metrics": "/metrics",
    }


@app.get("/api/health", include_in_schema=False)
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }


@app.get("/api/ready", include_in_schema=False)
@app.get("/ready")
def readiness_check():
    checks = {
        "postgres": "ready",
        "mongo": "ready",
    }

    try:
        check_postgres_connection()
    except Exception as error:
        checks["postgres"] = f"not_ready: {error.__class__.__name__}"

    try:
        check_mongo_connection()
    except Exception as error:
        checks["mongo"] = f"not_ready: {error.__class__.__name__}"

    if any(status != "ready" for status in checks.values()):
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "checks": checks,
            },
        )

    return {
        "status": "ready",
        "checks": checks,
    }


@app.get("/metrics", include_in_schema=False)
def metrics():
    lines = [
        "# HELP http_requests_total Total HTTP requests.",
        "# TYPE http_requests_total counter",
    ]

    for method, path, status_code in sorted(REQUEST_COUNT):
        labels = _format_metric_labels(
            method=method,
            path=path,
            status_code=status_code,
        )
        lines.append(f"http_requests_total{{{labels}}} {REQUEST_COUNT[(method, path, status_code)]}")

    lines.extend(
        [
            "# HELP http_request_duration_seconds HTTP request duration in seconds.",
            "# TYPE http_request_duration_seconds summary",
        ]
    )

    for method, path in sorted(REQUEST_LATENCY_SUM):
        labels = _format_metric_labels(
            method=method,
            path=path,
        )
        lines.append(
            "http_request_duration_seconds_sum"
            f"{{{labels}}} {REQUEST_LATENCY_SUM[(method, path)]:.6f}"
        )
        lines.append(
            "http_request_duration_seconds_count"
            f"{{{labels}}} {REQUEST_LATENCY_COUNT[(method, path)]}"
        )

    return Response(
        content="\n".join(lines) + "\n",
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


def _format_metric_labels(**labels: str) -> str:
    return ",".join(
        f'{key}="{_escape_metric_label(value)}"'
        for key, value in labels.items()
    )


def _escape_metric_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
