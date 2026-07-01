from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import settings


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

        bundled_metadata_path = (
            Path(settings.local_ml_artifact_dir) / "feature_metadata.json"
        )

        if bundled_metadata_path.exists():
            with bundled_metadata_path.open("r", encoding="utf-8") as file:
                self._metadata = json.load(file)
                return self._metadata

        cached_metadata_path = Path(settings.feature_metadata_cache_path)

        if cached_metadata_path.exists():
            with cached_metadata_path.open("r", encoding="utf-8") as file:
                self._metadata = json.load(file)
                return self._metadata

        raise ValueError(
            "Local feature metadata not found. Run "
            "`python -m ml_pipeline.train_local_models` to create local artifacts."
        )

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
