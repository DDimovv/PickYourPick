from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.hero_model import Hero
from app.models.item_model import Item


class MetadataRepository:
    def get_all_hero_names(
        self,
        db: Session,
    ) -> list[str]:
        statement = select(Hero.name).order_by(Hero.name)

        return list(db.scalars(statement).all())

    def get_all_item_names(
        self,
        db: Session,
    ) -> list[str]:
        statement = select(Item.name).order_by(Item.name)

        return list(db.scalars(statement).all())

    def get_existing_hero_names(
        self,
        db: Session,
        hero_names: list[str],
    ) -> set[str]:
        normalized_names = [
            hero_name.strip().lower()
            for hero_name in hero_names
            if hero_name.strip()
        ]

        if not normalized_names:
            return set()

        statement = select(Hero.name).where(
            Hero.name.in_(normalized_names)
        )

        return set(db.scalars(statement).all())

    def get_existing_item_names(
        self,
        db: Session,
        item_names: list[str],
    ) -> set[str]:
        normalized_names = [
            item_name.strip().lower()
            for item_name in item_names
            if item_name.strip()
        ]

        if not normalized_names:
            return set()

        statement = select(Item.name).where(
            Item.name.in_(normalized_names)
        )

        return set(db.scalars(statement).all())


metadata_repository = MetadataRepository()