from pymongo.database import Database
from sqlalchemy.orm import Session

from app.core.exceptions import (
    BadRecommendationRequestError,
    ModelUnavailableError,
)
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

        recommendation_log_repository.create_log(
            mongo_db=mongo_db,
            request_type="hero",
            payload=request.model_dump(),
        )

        raise ModelUnavailableError(
            "Hero recommendation model is not connected yet."
        )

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

        recommendation_log_repository.create_log(
            mongo_db=mongo_db,
            request_type="item",
            payload=request.model_dump(),
        )

        raise ModelUnavailableError(
            "Item recommendation model is not connected yet."
        )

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
        hero = request.hero.strip()

        if not hero:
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

    def _normalize_names(
        self,
        names: list[str],
    ) -> list[str]:
        return [
            name.strip().lower()
            for name in names
            if name.strip()
        ]


recommendation_service = RecommendationService()