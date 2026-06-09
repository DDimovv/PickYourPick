from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import (
    BadRecommendationRequestError,
    ModelUnavailableError,
)
from app.core.mongo_database import create_mongo_indexes
from app.core.postgres_database import create_postgres_tables
from app.routers import metadata_routes, recommendation_routes
from app.schedulers.daily_update_scheduler import (
    start_daily_update_scheduler,
    stop_daily_update_scheduler,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_postgres_tables()
    create_mongo_indexes()
    start_daily_update_scheduler()

    yield

    stop_daily_update_scheduler()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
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
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }