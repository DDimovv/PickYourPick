from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import boto3
from sqlalchemy import select

from app.core.config import settings
from app.core.mongo_database import get_mongo_db
from app.core.postgres_database import PostgresSessionLocal
from app.ml.model_paths import (
    HERO_METADATA_JSON_PATH,
    ITEM_METADATA_JSON_PATH,
    RAW_EXPORT_DIR,
    RAW_MATCHES_JSONL_PATH,
)
from app.models.hero_model import Hero
from app.models.item_model import Item


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def export_matches() -> None:
    mongo_db = get_mongo_db()

    RAW_EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    cursor = mongo_db["opendota_match_details"].find(
        {
            "players": {
                "$exists": True,
                "$ne": None,
            }
        }
    )

    count = 0

    with RAW_MATCHES_JSONL_PATH.open("w", encoding="utf-8") as file:
        for document in cursor:
            document.pop("_id", None)
            file.write(json.dumps(document, default=str) + "\n")
            count += 1

    print(f"Exported matches: {count}")


def export_postgres_metadata() -> None:
    with PostgresSessionLocal() as db:
        heroes = db.scalars(select(Hero)).all()
        items = db.scalars(select(Item)).all()

        hero_rows = [
            {
                "name": hero.name,
                "opendota_hero_id": hero.opendota_hero_id,
                "primary_attribute": hero.primary_attribute,
                "attack_type": hero.attack_type,
                "roles": hero.roles,
            }
            for hero in heroes
        ]

        item_rows = [
            {
                "name": item.name,
                "opendota_item_id": item.opendota_item_id,
                "category": item.category,
                "cost": item.cost,
            }
            for item in items
        ]

    write_json(HERO_METADATA_JSON_PATH, hero_rows)
    write_json(ITEM_METADATA_JSON_PATH, item_rows)

    print(f"Exported heroes: {len(hero_rows)}")
    print(f"Exported items: {len(item_rows)}")


def upload_to_s3() -> None:
    if not settings.sagemaker_bucket:
        raise ValueError("sagemaker_bucket is not configured.")

    s3_client = boto3.client("s3", region_name=settings.aws_region)

    uploads = [
        (
            RAW_MATCHES_JSONL_PATH,
            f"{settings.sagemaker_prefix}/raw/matches.jsonl",
        ),
        (
            HERO_METADATA_JSON_PATH,
            f"{settings.sagemaker_prefix}/raw/heroes.json",
        ),
        (
            ITEM_METADATA_JSON_PATH,
            f"{settings.sagemaker_prefix}/raw/items.json",
        ),
    ]

    for local_path, key in uploads:
        s3_client.upload_file(
            Filename=str(local_path),
            Bucket=settings.sagemaker_bucket,
            Key=key,
        )

        print(f"Uploaded s3://{settings.sagemaker_bucket}/{key}")


def main() -> None:
    export_matches()
    export_postgres_metadata()
    upload_to_s3()


if __name__ == "__main__":
    main()
