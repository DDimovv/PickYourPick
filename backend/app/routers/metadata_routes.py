from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.postgres_database import get_postgres_db
from app.schemas.metadata_schema import MetadataListResponse
from app.services.metadata_service import metadata_service


router = APIRouter(
    prefix="/metadata",
    tags=["Metadata"],
)


@router.get(
    "/heroes",
    response_model=MetadataListResponse,
)
def get_heroes(
    postgres_db: Session = Depends(get_postgres_db),
):
    return metadata_service.get_heroes(postgres_db)


@router.get(
    "/items",
    response_model=MetadataListResponse,
)
def get_items(
    postgres_db: Session = Depends(get_postgres_db),
):
    return metadata_service.get_items(postgres_db)