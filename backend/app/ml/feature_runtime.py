from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import boto3

from app.core.config import settings


BUNDLED_METADATA_PATH = Path("app/ml/local_artifacts/feature_metadata.json")
CACHED_METADATA_PATH = Path(
    os.getenv(
        "FEATURE_METADATA_CACHE_PATH",
        "/tmp/pickyourpick/feature_metadata.json",
    )
)
FEATURE_METADATA_S3_KEYS = [
    "processed/metadata/feature_metadata.json",
    "processed/metadata/hero_feature_metadata.json",
]


def normalize_name(value: Any) -> str:
    if value is None:
        return ""

    return str(value).strip().lower().replace("_", " ")


def get_minute_bucket(minute: int) -> str:
    if minute < 10:
        return "0_9"
    if minute < 20:
        return "10_19"
    if minute < 30:
        return "20_29"
    if minute < 40:
        return "30_39"
    return "40_plus"


class FeatureRuntime:
    def __init__(self) -> None:
        self._metadata: dict[str, Any] | None = None

    def load_metadata(self) -> dict[str, Any]:
        if self._metadata is not None:
            return self._metadata

        if BUNDLED_METADATA_PATH.exists():
            with BUNDLED_METADATA_PATH.open("r", encoding="utf-8") as file:
                self._metadata = json.load(file)
                return self._metadata

        if CACHED_METADATA_PATH.exists():
            with CACHED_METADATA_PATH.open("r", encoding="utf-8") as file:
                self._metadata = json.load(file)
                return self._metadata

        if not settings.sagemaker_bucket:
            raise ValueError("SAGEMAKER_BUCKET is not configured for feature metadata.")

        s3_client = boto3.client("s3", region_name=settings.aws_region)
        CACHED_METADATA_PATH.parent.mkdir(parents=True, exist_ok=True)

        download_errors = []

        for key in FEATURE_METADATA_S3_KEYS + [
            f"{settings.sagemaker_prefix}/pipeline/preprocessing/feature_metadata.json"
        ]:
            try:
                s3_client.download_file(
                    Bucket=settings.sagemaker_bucket,
                    Key=key,
                    Filename=str(CACHED_METADATA_PATH),
                )
                break
            except Exception as error:
                download_errors.append(f"{key}: {error}")
        else:
            raise ValueError(
                "Could not download feature metadata from S3. Tried: "
                + "; ".join(download_errors)
            )

        with CACHED_METADATA_PATH.open("r", encoding="utf-8") as file:
            self._metadata = json.load(file)

        return self._metadata

    def build_hero_row(
        self,
        allied_hero_ids: list[str],
        enemy_hero_ids: list[str],
    ) -> list[float]:
        metadata = self.load_metadata()

        row = {column: 0.0 for column in metadata["hero_feature_columns"]}

        for hero_id in allied_hero_ids:
            column = f"ally_hero_{hero_id}"
            if column in row:
                row[column] = 1.0

        for hero_id in enemy_hero_ids:
            column = f"enemy_hero_{hero_id}"
            if column in row:
                row[column] = 1.0

        return [row[column] for column in metadata["hero_feature_columns"]]

    def build_item_row(
        self,
        hero_id: str,
        enemy_hero_ids: list[str],
        current_items: list[str],
        minute: int,
        gold: int,
    ) -> list[float]:
        metadata = self.load_metadata()

        row = {column: 0.0 for column in metadata["item_feature_columns"]}

        hero_column = f"hero_{hero_id}"

        if hero_column in row:
            row[hero_column] = 1.0

        for enemy_hero_id in enemy_hero_ids:
            column = f"enemy_hero_{enemy_hero_id}"
            if column in row:
                row[column] = 1.0

        for item in current_items:
            column = f"current_item_{normalize_name(item)}"
            if column in row:
                row[column] = 1.0

        if "minute" in row:
            row["minute"] = float(minute)

        if "gold" in row:
            row["gold"] = float(gold)

        if "gold_per_min" in row:
            row["gold_per_min"] = 0.0

        if "xp_per_min" in row:
            row["xp_per_min"] = 0.0

        bucket_column = f"minute_bucket_{get_minute_bucket(minute)}"
        if bucket_column in row:
            row[bucket_column] = 1.0

        return [row[column] for column in metadata["item_feature_columns"]]


feature_runtime = FeatureRuntime()
