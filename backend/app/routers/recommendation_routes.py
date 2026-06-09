from fastapi import APIRouter, Depends
from pymongo.database import Database
from sqlalchemy.orm import Session

from app.core.mongo_database import get_mongo_db
from app.core.postgres_database import get_postgres_db
from app.schemas.recommendation_schema import (
    HeroRecommendationRequest,
    HeroRecommendationResponse,
    ItemRecommendationRequest,
    ItemRecommendationResponse,
)
from app.services.recommendation_service import recommendation_service


router = APIRouter(
    prefix="/recommendations",
    tags=["Recommendations"],
)


@router.post(
    "/heroes",
    response_model=HeroRecommendationResponse,
)
def recommend_heroes(
    request: HeroRecommendationRequest,
    postgres_db: Session = Depends(get_postgres_db),
    mongo_db: Database = Depends(get_mongo_db),
):
    return recommendation_service.recommend_heroes(
        request=request,
        postgres_db=postgres_db,
        mongo_db=mongo_db,
    )


@router.post(
    "/items",
    response_model=ItemRecommendationResponse,
)
def recommend_item(
    request: ItemRecommendationRequest,
    postgres_db: Session = Depends(get_postgres_db),
    mongo_db: Database = Depends(get_mongo_db),
):
    return recommendation_service.recommend_item(
        request=request,
        postgres_db=postgres_db,
        mongo_db=mongo_db,
    )