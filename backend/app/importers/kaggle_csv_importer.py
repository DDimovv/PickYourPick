from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd
from pymongo import UpdateOne
from pymongo.database import Database
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.hero_model import Hero
from app.models.item_model import Item


def normalize_string(value: Any) -> str | None:
    if value is None:
        return None

    if pd.isna(value):
        return None

    text = str(value).strip().replace("_", " ")

    if not text:
        return None

    return text.lower()


def normalize_optional_int(value: Any) -> int | None:
    if value is None:
        return None

    if pd.isna(value):
        return None

    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def get_first_existing_column(
    row: pd.Series,
    possible_columns: list[str],
) -> Any:
    for column in possible_columns:
        if column in row:
            return row[column]

    return None


def create_stable_row_hash(record: dict[str, Any]) -> str:
    record_text = str(sorted(record.items()))
    return hashlib.sha256(record_text.encode("utf-8")).hexdigest()


def import_heroes_csv(
    postgres_db: Session,
    csv_path: str,
) -> int:
    path = Path(csv_path)

    if not path.exists():
        print(f"Heroes CSV not found: {csv_path}")
        return 0

    df = pd.read_csv(path)

    existing_names = set(
        postgres_db.scalars(select(Hero.name)).all()
    )

    imported_count = 0

    for _, row in df.iterrows():
        raw_name = get_first_existing_column(
            row,
            ["localized_name", "name", "hero_name"],
        )

        name = normalize_string(raw_name)

        if not name or name in existing_names:
            continue

        opendota_hero_id = normalize_optional_int(
            get_first_existing_column(row, ["id", "hero_id"])
        )

        primary_attribute = normalize_string(
            get_first_existing_column(
                row,
                ["primary_attr", "primary_attribute"],
            )
        )

        attack_type = normalize_string(
            get_first_existing_column(row, ["attack_type"])
        )

        raw_roles = get_first_existing_column(row, ["roles", "role"])

        if isinstance(raw_roles, list):
            roles = ",".join(raw_roles)
        else:
            roles = normalize_string(raw_roles)

        hero = Hero(
            name=name,
            opendota_hero_id=opendota_hero_id,
            primary_attribute=primary_attribute,
            attack_type=attack_type,
            roles=roles,
        )

        postgres_db.add(hero)
        existing_names.add(name)
        imported_count += 1

    postgres_db.commit()

    return imported_count


def import_items_csv(
    postgres_db: Session,
    csv_path: str,
) -> int:
    path = Path(csv_path)

    if not path.exists():
        print(f"Items CSV not found: {csv_path}")
        return 0

    df = pd.read_csv(path)

    existing_items = postgres_db.scalars(select(Item)).all()
    existing_items_by_name = {
        item.name: item
        for item in existing_items
    }
    existing_items_by_opendota_id = {
        item.opendota_item_id: item
        for item in existing_items
        if item.opendota_item_id is not None
    }

    imported_count = 0

    for _, row in df.iterrows():
        raw_name = get_first_existing_column(
            row,
            ["localized_name", "item_name", "itemName", "name"],
        )

        name = normalize_string(raw_name)

        if not name:
            continue

        opendota_item_id = normalize_optional_int(
            get_first_existing_column(row, ["item_id", "itemId", "id"])
        )

        existing_item = existing_items_by_name.get(name)

        if existing_item is None and opendota_item_id is not None:
            existing_item = existing_items_by_opendota_id.get(opendota_item_id)

        if existing_item is not None:
            changed = False

            if (
                opendota_item_id is not None
                and existing_item.opendota_item_id != opendota_item_id
                and opendota_item_id not in existing_items_by_opendota_id
            ):
                existing_item.opendota_item_id = opendota_item_id
                existing_items_by_opendota_id[opendota_item_id] = existing_item
                changed = True

            if existing_item.name != name and name not in existing_items_by_name:
                existing_items_by_name.pop(existing_item.name, None)
                existing_item.name = name
                existing_items_by_name[name] = existing_item
                changed = True

            if changed:
                imported_count += 1

            continue

        item = Item(
            name=name,
            opendota_item_id=opendota_item_id,
            category=None,
            cost=None,
        )

        postgres_db.add(item)
        existing_items_by_name[name] = item

        if opendota_item_id is not None:
            existing_items_by_opendota_id[opendota_item_id] = item

        imported_count += 1

    postgres_db.commit()

    return imported_count


def import_matches_csv_to_mongo(
    mongo_db: Database,
    csv_path: str,
) -> int:
    path = Path(csv_path)

    if not path.exists():
        print(f"Matches CSV not found: {csv_path}")
        return 0

    df = pd.read_csv(path)

    if df.empty:
        return 0

    records = df.where(pd.notnull(df), None).to_dict(orient="records")

    operations = []

    for record in records:
        match_id = record.get("match_id")

        if match_id is None:
            row_hash = create_stable_row_hash(record)

            operations.append(
                UpdateOne(
                    {"_kaggle_row_hash": row_hash},
                    {
                        "$setOnInsert": {
                            **record,
                            "_kaggle_row_hash": row_hash,
                            "source": "kaggle",
                        }
                    },
                    upsert=True,
                )
            )

            continue

        operations.append(
            UpdateOne(
                {"match_id": int(match_id)},
                {
                    "$setOnInsert": {
                        **record,
                        "match_id": int(match_id),
                        "source": "kaggle",
                    }
                },
                upsert=True,
            )
        )

    if not operations:
        return 0

    result = mongo_db["kaggle_matches_raw"].bulk_write(
        operations,
        ordered=False,
    )

    return result.upserted_count
