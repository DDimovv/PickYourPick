from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
from pymongo import UpdateOne
from pymongo.database import Database
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.hero_model import Hero
from app.models.item_model import Item


KAGGLE_MATCH_FILE = "match.csv"
KAGGLE_PLAYERS_FILE = "players.csv"
KAGGLE_HERO_NAMES_FILE = "hero_names.csv"
KAGGLE_ITEM_IDS_FILE = "item_ids.csv"

KAGGLE_FILENAMES = (
    KAGGLE_MATCH_FILE,
    KAGGLE_PLAYERS_FILE,
    KAGGLE_HERO_NAMES_FILE,
    KAGGLE_ITEM_IDS_FILE,
)

LOCAL_FILE_ALIASES = {
    KAGGLE_MATCH_FILE: ("matches.csv",),
    KAGGLE_HERO_NAMES_FILE: ("heroes.csv",),
    KAGGLE_ITEM_IDS_FILE: ("items.csv",),
}

MATCH_REQUIRED_COLUMNS = {"match_id"}
PLAYERS_REQUIRED_COLUMNS = {"match_id", "hero_id", "player_slot"}
HERO_NAMES_REQUIRED_COLUMNS = {"hero_id", "localized_name"}
ITEM_IDS_REQUIRED_COLUMNS = {"item_id", "item_name"}

CHUNK_SIZE = 5000


@dataclass(frozen=True)
class MetadataImportStats:
    inserted: int
    updated: int
    skipped: int
    total: int


@dataclass(frozen=True)
class RawImportStats:
    upserted: int
    updated: int
    skipped: int
    total: int


def clean_value(value: Any) -> Any:
    if value is None:
        return None

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value


def clean_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        key: clean_value(value)
        for key, value in record.items()
    }


def normalize_name(value: Any) -> str | None:
    value = clean_value(value)

    if value is None:
        return None

    text = str(value).strip().replace("_", " ")

    if not text:
        return None

    return text.lower()


def normalize_optional_int(value: Any) -> int | None:
    value = clean_value(value)

    if value is None:
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def create_stable_row_hash(record: dict[str, Any]) -> str:
    record_text = str(sorted(record.items()))
    return hashlib.sha256(record_text.encode("utf-8")).hexdigest()


def resolve_dataset_file(data_dir: Path, filename: str) -> Path:
    canonical_path = data_dir / filename

    if canonical_path.exists():
        return canonical_path

    for alias in LOCAL_FILE_ALIASES.get(filename, ()):
        alias_path = data_dir / alias

        if alias_path.exists():
            print(f"Using backward-compatible alias {alias} for {filename}.")
            return alias_path

    return canonical_path


def require_file(path: Path, description: str) -> None:
    if not path.exists():
        raise FileNotFoundError(
            f"Missing required {description}: {path}. "
            f"Expected Devin Anzelmo Dota 2 Matches file '{path.name}'."
        )


def validate_columns(
    csv_path: Path,
    required_columns: set[str],
    description: str,
) -> list[str]:
    require_file(csv_path, description)

    columns = list(pd.read_csv(csv_path, nrows=0).columns)
    missing_columns = sorted(required_columns - set(columns))

    if missing_columns:
        raise ValueError(
            f"{description} is missing required columns {missing_columns}. "
            f"Actual columns found in {csv_path}: {columns}"
        )

    return columns


def iter_csv_chunks(
    csv_path: Path,
    limit: int | None,
    chunksize: int = CHUNK_SIZE,
) -> Iterable[pd.DataFrame]:
    remaining = limit

    for chunk in pd.read_csv(csv_path, chunksize=chunksize):
        if remaining is not None:
            if remaining <= 0:
                break

            chunk = chunk.head(remaining)
            remaining -= len(chunk)

        if not chunk.empty:
            yield chunk


def count_table_rows(postgres_db: Session, model: type[Hero] | type[Item]) -> int:
    statement = select(func.count()).select_from(model)

    return int(postgres_db.scalar(statement) or 0)


def import_hero_names_csv(
    postgres_db: Session,
    csv_path: str | Path,
) -> MetadataImportStats:
    path = Path(csv_path)

    validate_columns(
        csv_path=path,
        required_columns=HERO_NAMES_REQUIRED_COLUMNS,
        description="hero metadata CSV",
    )

    df = pd.read_csv(path)

    existing_heroes = postgres_db.scalars(select(Hero)).all()
    existing_by_hero_id = {
        hero.opendota_hero_id: hero
        for hero in existing_heroes
        if hero.opendota_hero_id is not None
    }
    existing_by_name = {
        hero.name: hero
        for hero in existing_heroes
    }

    inserted = 0
    updated = 0
    skipped = 0

    for _, row in df.iterrows():
        hero_id = normalize_optional_int(row["hero_id"])
        name = normalize_name(row["localized_name"])

        if hero_id is None or name is None:
            skipped += 1
            continue

        hero = existing_by_hero_id.get(hero_id) or existing_by_name.get(name)

        if hero is None:
            hero = Hero(
                name=name,
                opendota_hero_id=hero_id,
                primary_attribute=None,
                attack_type=None,
                roles=None,
            )
            postgres_db.add(hero)
            existing_by_hero_id[hero_id] = hero
            existing_by_name[name] = hero
            inserted += 1
            continue

        changed = False

        if hero.name != name:
            hero.name = name
            changed = True

        if hero.opendota_hero_id != hero_id:
            hero.opendota_hero_id = hero_id
            changed = True

        if changed:
            updated += 1
        else:
            skipped += 1

    postgres_db.commit()

    return MetadataImportStats(
        inserted=inserted,
        updated=updated,
        skipped=skipped,
        total=count_table_rows(postgres_db, Hero),
    )


def infer_item_category(item_name: str) -> str | None:
    if item_name.startswith("recipe "):
        return "recipe"

    return None


def import_item_ids_csv(
    postgres_db: Session,
    csv_path: str | Path,
) -> MetadataImportStats:
    path = Path(csv_path)

    validate_columns(
        csv_path=path,
        required_columns=ITEM_IDS_REQUIRED_COLUMNS,
        description="item metadata CSV",
    )

    df = pd.read_csv(path)

    existing_items = postgres_db.scalars(select(Item)).all()
    existing_by_item_id = {
        item.opendota_item_id: item
        for item in existing_items
        if item.opendota_item_id is not None
    }
    existing_by_name = {
        item.name: item
        for item in existing_items
    }

    inserted = 0
    updated = 0
    skipped = 0

    for _, row in df.iterrows():
        item_id = normalize_optional_int(row["item_id"])
        name = normalize_name(row["item_name"])

        if item_id is None or name is None:
            skipped += 1
            continue

        category = infer_item_category(name)
        item = existing_by_item_id.get(item_id) or existing_by_name.get(name)

        if item is None:
            item = Item(
                name=name,
                opendota_item_id=item_id,
                category=category,
                cost=None,
            )
            postgres_db.add(item)
            existing_by_item_id[item_id] = item
            existing_by_name[name] = item
            inserted += 1
            continue

        changed = False

        if item.name != name:
            item.name = name
            changed = True

        if item.opendota_item_id != item_id:
            item.opendota_item_id = item_id
            changed = True

        if item.category != category:
            item.category = category
            changed = True

        if changed:
            updated += 1
        else:
            skipped += 1

    postgres_db.commit()

    return MetadataImportStats(
        inserted=inserted,
        updated=updated,
        skipped=skipped,
        total=count_table_rows(postgres_db, Item),
    )


def build_match_operation(record: dict[str, Any]) -> UpdateOne:
    match_id = normalize_optional_int(record.get("match_id"))
    document = {
        **record,
        "source": "kaggle_dota_2_matches",
    }

    if match_id is None:
        row_hash = create_stable_row_hash(document)
        document["_kaggle_row_hash"] = row_hash

        return UpdateOne(
            {"_kaggle_row_hash": row_hash},
            {"$set": document},
            upsert=True,
        )

    document["match_id"] = match_id

    return UpdateOne(
        {"match_id": match_id},
        {"$set": document},
        upsert=True,
    )


def build_player_operation(record: dict[str, Any]) -> UpdateOne:
    match_id = normalize_optional_int(record.get("match_id"))
    player_slot = normalize_optional_int(record.get("player_slot"))
    document = {
        **record,
        "source": "kaggle_dota_2_matches",
    }

    if match_id is None or player_slot is None:
        row_hash = create_stable_row_hash(document)
        document["_kaggle_row_hash"] = row_hash

        return UpdateOne(
            {"_kaggle_row_hash": row_hash},
            {"$set": document},
            upsert=True,
        )

    document["match_id"] = match_id
    document["player_slot"] = player_slot
    document["_kaggle_player_key"] = f"{match_id}:{player_slot}"

    return UpdateOne(
        {
            "match_id": match_id,
            "player_slot": player_slot,
        },
        {"$set": document},
        upsert=True,
    )


def import_raw_csv_to_mongo(
    mongo_db: Database,
    csv_path: str | Path,
    collection_name: str,
    required_columns: set[str],
    description: str,
    operation_builder: Any,
    limit: int | None = None,
) -> RawImportStats:
    path = Path(csv_path)

    validate_columns(
        csv_path=path,
        required_columns=required_columns,
        description=description,
    )

    upserted = 0
    updated = 0
    skipped = 0

    for chunk in iter_csv_chunks(path, limit=limit):
        records = chunk.where(pd.notnull(chunk), None).to_dict(orient="records")
        operations = [
            operation_builder(clean_record(record))
            for record in records
        ]

        if not operations:
            continue

        result = mongo_db[collection_name].bulk_write(
            operations,
            ordered=False,
        )

        upserted += result.upserted_count
        updated += result.modified_count
        skipped += max(result.matched_count - result.modified_count, 0)

    return RawImportStats(
        upserted=upserted,
        updated=updated,
        skipped=skipped,
        total=mongo_db[collection_name].count_documents({}),
    )


def import_match_csv_to_mongo(
    mongo_db: Database,
    csv_path: str | Path,
    limit: int | None = None,
) -> RawImportStats:
    return import_raw_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path=csv_path,
        collection_name="kaggle_matches_raw",
        required_columns=MATCH_REQUIRED_COLUMNS,
        description="match-level Kaggle CSV",
        operation_builder=build_match_operation,
        limit=limit,
    )


def import_players_csv_to_mongo(
    mongo_db: Database,
    csv_path: str | Path,
    limit: int | None = None,
) -> RawImportStats:
    return import_raw_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path=csv_path,
        collection_name="kaggle_players_raw",
        required_columns=PLAYERS_REQUIRED_COLUMNS,
        description="player-level Kaggle CSV",
        operation_builder=build_player_operation,
        limit=limit,
    )
