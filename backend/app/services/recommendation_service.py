from pymongo.database import Database
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRecommendationRequestError
from app.ml.xgboost_recommender import xgboost_recommender
from app.models.hero_model import Hero
from app.repositories.metadata_repository import metadata_repository
from app.repositories.recommendation_log_repository import (
    recommendation_log_repository,
)
from app.schemas.recommendation_schema import (
    HeroRecommendationRequest,
    HeroRecommendationResponse,
    ItemRecommendationRequest,
    ItemRecommendationResponse,
)


class RecommendationService:
    def recommend_heroes(
        self,
        request: HeroRecommendationRequest,
        postgres_db: Session,
        mongo_db: Database,
    ) -> HeroRecommendationResponse:
        self._validate_hero_request(request)

        self._validate_known_heroes(
            postgres_db=postgres_db,
            hero_names=request.allied_heroes + request.enemy_heroes,
        )

        allied_hero_ids = self._hero_names_to_ids(
            postgres_db=postgres_db,
            hero_names=request.allied_heroes,
        )

        enemy_hero_ids = self._hero_names_to_ids(
            postgres_db=postgres_db,
            hero_names=request.enemy_heroes,
        )

        recommended_hero_ids = xgboost_recommender.recommend_heroes(
            allied_hero_ids=allied_hero_ids,
            enemy_hero_ids=enemy_hero_ids,
            top_n=3,
        )

        recommended_heroes = self._hero_ids_to_names(
            postgres_db=postgres_db,
            hero_ids=recommended_hero_ids,
        )

        response = HeroRecommendationResponse(
            recommended_heroes=recommended_heroes,
            explanation=(
                "Recommended using the SageMaker XGBoost endpoint when available; "
                "local fallback is used when the endpoint is unavailable."
            ),
        )

        recommendation_log_repository.create_log(
            mongo_db=mongo_db,
            request_type="hero",
            payload=request.model_dump(),
            result=response.model_dump(),
            status="completed",
        )

        return response

    def recommend_item(
        self,
        request: ItemRecommendationRequest,
        postgres_db: Session,
        mongo_db: Database,
    ) -> ItemRecommendationResponse:
        self._validate_item_request(request)

        self._validate_known_heroes(
            postgres_db=postgres_db,
            hero_names=[request.hero] + request.enemy_heroes,
        )

        self._validate_known_items(
            postgres_db=postgres_db,
            item_names=request.current_items,
        )

        hero_ids = self._hero_names_to_ids(
            postgres_db=postgres_db,
            hero_names=[request.hero],
        )

        enemy_hero_ids = self._hero_names_to_ids(
            postgres_db=postgres_db,
            hero_names=request.enemy_heroes,
        )

        if not hero_ids:
            raise BadRecommendationRequestError(
                f"Could not map hero to OpenDota ID: {request.hero}"
            )

        recommended_item = xgboost_recommender.recommend_item(
            hero_id=hero_ids[0],
            enemy_hero_ids=enemy_hero_ids,
            current_items=request.current_items,
            minute=request.minute,
            gold=request.gold,
        )
        recommended_item = self._ensure_known_recommended_item(
            postgres_db=postgres_db,
            recommended_item=recommended_item,
            current_items=request.current_items,
        )

        response = ItemRecommendationResponse(
            recommended_item=recommended_item,
            explanation=(
                "Recommended using the SageMaker XGBoost endpoint when available; "
                "local fallback is used when the endpoint is unavailable."
            ),
        )

        recommendation_log_repository.create_log(
            mongo_db=mongo_db,
            request_type="item",
            payload=request.model_dump(),
            result=response.model_dump(),
            status="completed",
        )

        return response

    def _hero_names_to_ids(
        self,
        postgres_db: Session,
        hero_names: list[str],
    ) -> list[str]:
        normalized_names = self._normalize_names(hero_names)

        if not normalized_names:
            return []

        statement = select(Hero).where(Hero.name.in_(normalized_names))

        heroes = postgres_db.scalars(statement).all()

        return [
            str(hero.opendota_hero_id)
            for hero in heroes
            if hero.opendota_hero_id is not None
        ]

    def _hero_ids_to_names(
        self,
        postgres_db: Session,
        hero_ids: list[str],
    ) -> list[str]:
        int_ids = [
            int(hero_id)
            for hero_id in hero_ids
            if str(hero_id).isdigit()
        ]

        if not int_ids:
            return []

        statement = select(Hero).where(Hero.opendota_hero_id.in_(int_ids))

        heroes = postgres_db.scalars(statement).all()

        id_to_name = {
            str(hero.opendota_hero_id): hero.name
            for hero in heroes
        }

        return [
            id_to_name[hero_id]
            for hero_id in hero_ids
            if hero_id in id_to_name
        ]

    def _validate_hero_request(
        self,
        request: HeroRecommendationRequest,
    ) -> None:
        allied_heroes = self._normalize_names(request.allied_heroes)
        enemy_heroes = self._normalize_names(request.enemy_heroes)

        duplicate_heroes = set(allied_heroes).intersection(enemy_heroes)

        if duplicate_heroes:
            raise BadRecommendationRequestError(
                f"The same hero cannot be both allied and enemy: {duplicate_heroes}"
            )

    def _validate_item_request(
        self,
        request: ItemRecommendationRequest,
    ) -> None:
        if not request.hero.strip():
            raise BadRecommendationRequestError("Hero name cannot be empty.")

        if request.gold < 0:
            raise BadRecommendationRequestError("Gold cannot be negative.")

        if request.minute < 0:
            raise BadRecommendationRequestError("Minute cannot be negative.")

    def _validate_known_heroes(
        self,
        postgres_db: Session,
        hero_names: list[str],
    ) -> None:
        normalized_hero_names = self._normalize_names(hero_names)

        existing_hero_names = metadata_repository.get_existing_hero_names(
            db=postgres_db,
            hero_names=normalized_hero_names,
        )

        unknown_hero_names = set(normalized_hero_names) - existing_hero_names

        if unknown_hero_names:
            raise BadRecommendationRequestError(
                f"Unknown heroes: {unknown_hero_names}"
            )

    def _validate_known_items(
        self,
        postgres_db: Session,
        item_names: list[str],
    ) -> None:
        normalized_item_names = self._normalize_names(item_names)

        if not normalized_item_names:
            return

        existing_item_names = metadata_repository.get_existing_item_names(
            db=postgres_db,
            item_names=normalized_item_names,
        )

        unknown_item_names = set(normalized_item_names) - existing_item_names

        if unknown_item_names:
            raise BadRecommendationRequestError(
                f"Unknown items: {unknown_item_names}"
            )

    def _ensure_known_recommended_item(
        self,
        postgres_db: Session,
        recommended_item: str,
        current_items: list[str],
    ) -> str:
        normalized_recommended_item = recommended_item.strip().lower().replace("_", " ")
        existing_item_names = metadata_repository.get_existing_item_names(
            db=postgres_db,
            item_names=[normalized_recommended_item],
        )

        if normalized_recommended_item in existing_item_names:
            return normalized_recommended_item

        current_item_set = set(self._normalize_names(current_items))

        for item_name in metadata_repository.get_all_item_names(postgres_db):
            if item_name not in current_item_set:
                return item_name

        return normalized_recommended_item

    def _normalize_names(self, names: list[str]) -> list[str]:
        return [
            name.strip().lower().replace("_", " ")
            for name in names
            if name.strip()
        ]


recommendation_service = RecommendationService()
