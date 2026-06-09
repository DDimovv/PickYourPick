from sqlalchemy.orm import Session

from app.repositories.metadata_repository import metadata_repository
from app.schemas.metadata_schema import MetadataListResponse


class MetadataService:
    def get_heroes(
        self,
        db: Session,
    ) -> MetadataListResponse:
        hero_names = metadata_repository.get_all_hero_names(db)

        return MetadataListResponse(
            items=hero_names,
        )

    def get_items(
        self,
        db: Session,
    ) -> MetadataListResponse:
        item_names = metadata_repository.get_all_item_names(db)

        return MetadataListResponse(
            items=item_names,
        )


metadata_service = MetadataService()