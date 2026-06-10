from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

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


Instrumentator().instrument(app).expose(
    app,
    endpoint="/metrics",
)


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


@app.get("/")
def root():
    return {
        "message": "PickYourPick API is running",
        "docs": "/docs",
        "metrics": "/metrics",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }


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
