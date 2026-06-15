from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import boto3
import pandas as pd
from sqlalchemy import select

from app.core.config import settings
from app.core.mongo_database import get_mongo_db
from app.core.postgres_database import PostgresSessionLocal
from app.models.hero_model import Hero
from app.models.item_model import Item


PROCESSED_S3_PREFIX = "processed"
LOCAL_OUTPUT_DIR = Path("ml_outputs")
ITEM_SLOT_COLUMNS = [
    "item_0",
    "item_1",
    "item_2",
    "item_3",
    "item_4",
    "item_5",
    "backpack_0",
    "backpack_1",
    "backpack_2",
    "item_neutral",
]


@dataclass
class PreprocessStats:
    raw_matches_read: int = 0
    raw_players_read: int = 0
    hero_training_rows: int = 0
    item_training_rows: int = 0
    skipped_rows: Counter[str] = field(default_factory=Counter)
    uploaded_s3_paths: list[str] = field(default_factory=list)


def normalize_name(value: Any) -> str:
    if value is None:
        return ""

    return str(value).strip().lower().replace("_", " ")


def safe_int(value: Any) -> int | None:
    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def is_radiant_player(player: dict[str, Any]) -> bool | None:
    player_slot = safe_int(player.get("player_slot"))

    if player_slot is not None:
        return player_slot < 128

    for key in ("isRadiant", "is_radiant", "radiant"):
        value = player.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
            return value.strip().lower() == "true"

    team = player.get("team") or player.get("player_team")
    if isinstance(team, str):
        normalized_team = team.strip().lower()
        if normalized_team in {"radiant", "dire"}:
            return normalized_team == "radiant"

    return None


def minute_bucket(minute: int) -> str:
    if minute < 10:
        return "0_9"
    if minute < 20:
        return "10_19"
    if minute < 30:
        return "20_29"
    if minute < 40:
        return "30_39"
    return "40_plus"


def load_postgres_metadata() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    with PostgresSessionLocal() as db:
        heroes = db.scalars(select(Hero).order_by(Hero.opendota_hero_id)).all()
        items = db.scalars(select(Item).order_by(Item.opendota_item_id)).all()

        hero_rows = [
            {
                "name": hero.name,
                "opendota_hero_id": hero.opendota_hero_id,
            }
            for hero in heroes
            if hero.opendota_hero_id is not None
        ]

        item_rows = [
            {
                "name": item.name,
                "opendota_item_id": item.opendota_item_id,
                "category": item.category,
                "cost": item.cost,
            }
            for item in items
            if item.opendota_item_id is not None and item.name
        ]

    return hero_rows, item_rows


def build_metadata(
    heroes: list[dict[str, Any]],
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    hero_ids = sorted(
        {str(hero["opendota_hero_id"]) for hero in heroes},
        key=lambda value: int(value),
    )

    item_names = sorted({normalize_name(item["name"]) for item in items if item["name"]})

    hero_feature_columns = (
        [f"ally_hero_{hero_id}" for hero_id in hero_ids]
        + [f"enemy_hero_{hero_id}" for hero_id in hero_ids]
    )

    item_feature_columns = (
        [f"hero_{hero_id}" for hero_id in hero_ids]
        + [f"enemy_hero_{hero_id}" for hero_id in hero_ids]
        + [f"current_item_{item_name}" for item_name in item_names]
        + ["minute", "gold", "gold_per_min", "xp_per_min"]
        + [
            "minute_bucket_0_9",
            "minute_bucket_10_19",
            "minute_bucket_20_29",
            "minute_bucket_30_39",
            "minute_bucket_40_plus",
        ]
    )

    return {
        "hero_ids": hero_ids,
        "item_names": item_names,
        "hero_feature_columns": hero_feature_columns,
        "item_feature_columns": item_feature_columns,
        "hero_name_to_id": {
            normalize_name(hero["name"]): str(hero["opendota_hero_id"])
            for hero in heroes
        },
        "hero_id_to_name": {
            str(hero["opendota_hero_id"]): normalize_name(hero["name"])
            for hero in heroes
        },
        "item_id_to_name": {
            str(item["opendota_item_id"]): normalize_name(item["name"])
            for item in items
        },
        "item_costs": {
            normalize_name(item["name"]): item["cost"]
            for item in items
            if item.get("cost") is not None
        },
        "item_cost_feature_policy": "excluded_from_item_features",
        "item_model_limitation": (
            "Kaggle players.csv contains final inventory columns, not purchase order. "
            "The item model is trained as common/core item prediction from final held "
            "items and contextual features, not true sequential next-item prediction."
        ),
    }


def selected_match_ids(limit_matches: int | None) -> list[int] | None:
    if limit_matches is None:
        return None

    mongo_db = get_mongo_db()
    cursor = mongo_db["kaggle_players_raw"].find(
        {"match_id": {"$ne": None}},
        {"match_id": 1},
    ).sort("match_id", 1)

    match_ids: list[int] = []
    seen: set[int] = set()

    for document in cursor:
        match_id = safe_int(document.get("match_id"))
        if match_id is None or match_id in seen:
            continue

        seen.add(match_id)
        match_ids.append(match_id)

        if len(match_ids) >= limit_matches:
            break

    return match_ids


def load_raw_data(
    limit_matches: int | None,
    stats: PreprocessStats,
) -> tuple[dict[int, dict[str, Any]], dict[int, list[dict[str, Any]]]]:
    mongo_db = get_mongo_db()
    match_ids = selected_match_ids(limit_matches)

    if match_ids is None:
        player_query: dict[str, Any] = {"match_id": {"$ne": None}}
        match_query: dict[str, Any] = {"match_id": {"$ne": None}}
    else:
        player_query = {"match_id": {"$in": match_ids}}
        match_query = {"match_id": {"$in": match_ids}}

    matches_by_id: dict[int, dict[str, Any]] = {}
    for match in mongo_db["kaggle_matches_raw"].find(match_query):
        match_id = safe_int(match.get("match_id"))
        if match_id is None:
            continue

        matches_by_id[match_id] = match

    players_by_match_id: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for player in mongo_db["kaggle_players_raw"].find(player_query):
        match_id = safe_int(player.get("match_id"))
        if match_id is None:
            stats.skipped_rows["player_missing_match_id"] += 1
            continue

        players_by_match_id[match_id].append(player)

    stats.raw_matches_read = len(matches_by_id)
    stats.raw_players_read = sum(len(players) for players in players_by_match_id.values())

    return matches_by_id, players_by_match_id


def clean_players(
    players: list[dict[str, Any]],
    known_hero_ids: set[str],
    stats: PreprocessStats,
) -> list[dict[str, Any]]:
    cleaned = []

    for player in players:
        hero_id = safe_int(player.get("hero_id"))
        is_radiant = is_radiant_player(player)

        if hero_id is None:
            stats.skipped_rows["player_missing_hero_id"] += 1
            continue

        hero_id_text = str(hero_id)

        if hero_id_text not in known_hero_ids:
            stats.skipped_rows["player_unknown_hero_id"] += 1
            continue

        if is_radiant is None:
            stats.skipped_rows["player_missing_team"] += 1
            continue

        cleaned.append(
            {
                **player,
                "hero_id": hero_id_text,
                "is_radiant": is_radiant,
            }
        )

    return cleaned


def build_hero_row(
    allied_hero_ids: list[str],
    enemy_hero_ids: list[str],
    metadata: dict[str, Any],
) -> list[float]:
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


def extract_item_names(
    player: dict[str, Any],
    item_id_to_name: dict[str, str],
) -> list[str]:
    item_names = []
    seen = set()

    for column in ITEM_SLOT_COLUMNS:
        item_id = safe_int(player.get(column))

        if item_id is None or item_id <= 0:
            continue

        item_name = item_id_to_name.get(str(item_id))

        if not item_name or item_name in seen:
            continue

        item_names.append(item_name)
        seen.add(item_name)

    return item_names


def build_item_row(
    hero_id: str,
    enemy_hero_ids: list[str],
    current_items: list[str],
    minute: int,
    gold: int,
    gold_per_min: int,
    xp_per_min: int,
    metadata: dict[str, Any],
) -> list[float]:
    row = {column: 0.0 for column in metadata["item_feature_columns"]}

    hero_column = f"hero_{hero_id}"
    if hero_column in row:
        row[hero_column] = 1.0

    for enemy_hero_id in enemy_hero_ids:
        column = f"enemy_hero_{enemy_hero_id}"
        if column in row:
            row[column] = 1.0

    for item_name in current_items:
        column = f"current_item_{normalize_name(item_name)}"
        if column in row:
            row[column] = 1.0

    row["minute"] = float(minute)
    row["gold"] = float(gold)
    row["gold_per_min"] = float(gold_per_min)
    row["xp_per_min"] = float(xp_per_min)
    row[f"minute_bucket_{minute_bucket(minute)}"] = 1.0

    return [row[column] for column in metadata["item_feature_columns"]]


def match_minute(match: dict[str, Any] | None) -> int:
    if match is None:
        return 0

    duration = safe_int(match.get("duration"))
    if duration is None:
        return 0

    return max(0, duration // 60)


def player_int(player: dict[str, Any], *keys: str) -> int:
    for key in keys:
        value = safe_int(player.get(key))
        if value is not None:
            return max(0, value)

    return 0


def build_datasets(
    matches_by_id: dict[int, dict[str, Any]],
    players_by_match_id: dict[int, list[dict[str, Any]]],
    metadata: dict[str, Any],
    stats: PreprocessStats,
) -> tuple[list[list[float]], list[str], list[list[float]], list[str]]:
    hero_features: list[list[float]] = []
    hero_labels: list[str] = []
    item_features: list[list[float]] = []
    item_labels: list[str] = []
    known_hero_ids = set(metadata["hero_ids"])
    item_id_to_name = metadata["item_id_to_name"]

    for match_id, raw_players in players_by_match_id.items():
        players = clean_players(raw_players, known_hero_ids, stats)

        if len(players) < 2:
            stats.skipped_rows["match_not_enough_valid_players"] += 1
            continue

        radiant_players = [player for player in players if player["is_radiant"]]
        dire_players = [player for player in players if not player["is_radiant"]]

        if not radiant_players or not dire_players:
            stats.skipped_rows["match_missing_one_team"] += 1
            continue

        for target_player in players:
            target_hero_id = target_player["hero_id"]
            target_is_radiant = target_player["is_radiant"]

            allied_ids = [
                player["hero_id"]
                for player in players
                if player["is_radiant"] == target_is_radiant
                and player["hero_id"] != target_hero_id
            ]
            enemy_ids = [
                player["hero_id"]
                for player in players
                if player["is_radiant"] != target_is_radiant
            ]

            if not allied_ids or not enemy_ids:
                stats.skipped_rows["hero_row_missing_context"] += 1
                continue

            hero_features.append(
                build_hero_row(
                    allied_hero_ids=allied_ids,
                    enemy_hero_ids=enemy_ids,
                    metadata=metadata,
                )
            )
            hero_labels.append(target_hero_id)

        minute = match_minute(matches_by_id.get(match_id))

        for player in players:
            final_items = extract_item_names(player, item_id_to_name)

            if not final_items:
                stats.skipped_rows["item_row_no_final_items"] += 1
                continue

            enemy_ids = [
                other["hero_id"]
                for other in players
                if other["is_radiant"] != player["is_radiant"]
            ]

            gold = player_int(player, "gold", "net_worth")
            gold_per_min = player_int(player, "gold_per_min", "gpm")
            xp_per_min = player_int(player, "xp_per_min", "xpm")

            # players.csv only contains final inventory, so this is a core-item
            # prediction proxy. It is not a true chronological purchase sequence.
            for index, target_item in enumerate(final_items):
                current_items = final_items[:index]
                item_features.append(
                    build_item_row(
                        hero_id=player["hero_id"],
                        enemy_hero_ids=enemy_ids,
                        current_items=current_items,
                        minute=minute,
                        gold=gold,
                        gold_per_min=gold_per_min,
                        xp_per_min=xp_per_min,
                        metadata=metadata,
                    )
                )
                item_labels.append(target_item)

    stats.hero_training_rows = len(hero_features)
    stats.item_training_rows = len(item_features)

    return hero_features, hero_labels, item_features, item_labels


def build_label_mapping(labels: list[str]) -> dict[str, int]:
    return {
        label: index
        for index, label in enumerate(sorted(set(labels)))
    }


def split_dataset(
    features: list[list[float]],
    labels: list[str],
    min_count_per_label: int = 3,
) -> tuple[
    tuple[list[list[float]], list[str]],
    tuple[list[list[float]], list[str]],
    tuple[list[list[float]], list[str]],
]:
    label_counts = Counter(labels)
    grouped: dict[str, list[list[float]]] = defaultdict(list)

    for feature_row, label in zip(features, labels):
        if label_counts[label] >= min_count_per_label:
            grouped[label].append(feature_row)

    train_features: list[list[float]] = []
    train_labels: list[str] = []
    validation_features: list[list[float]] = []
    validation_labels: list[str] = []
    test_features: list[list[float]] = []
    test_labels: list[str] = []

    random_generator = random.Random(42)

    for label, rows in grouped.items():
        random_generator.shuffle(rows)

        train_count = max(1, int(len(rows) * 0.8))
        validation_count = max(1, int(len(rows) * 0.1))

        if train_count + validation_count >= len(rows):
            train_count = max(1, len(rows) - 2)
            validation_count = 1

        train_rows = rows[:train_count]
        validation_rows = rows[train_count : train_count + validation_count]
        test_rows = rows[train_count + validation_count :]

        train_features.extend(train_rows)
        train_labels.extend([label] * len(train_rows))
        validation_features.extend(validation_rows)
        validation_labels.extend([label] * len(validation_rows))
        test_features.extend(test_rows)
        test_labels.extend([label] * len(test_rows))

    return (
        (train_features, train_labels),
        (validation_features, validation_labels),
        (test_features, test_labels),
    )


def write_csv_dataset(
    output_path: Path,
    features: list[list[float]],
    labels: list[str],
    label_to_class: dict[str, int],
) -> None:
    if not features:
        raise ValueError(f"No rows available for {output_path}")

    rows = [
        [label_to_class[label], *feature_row]
        for feature_row, label in zip(features, labels)
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(output_path, index=False, header=False)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def write_processed_outputs(
    output_dir: Path,
    metadata: dict[str, Any],
    hero_features: list[list[float]],
    hero_labels: list[str],
    item_features: list[list[float]],
    item_labels: list[str],
) -> None:
    if len(set(hero_labels)) < 2:
        raise ValueError("Hero dataset needs at least two target classes.")
    if len(set(item_labels)) < 2:
        raise ValueError("Item dataset needs at least two target classes.")

    hero_train, hero_validation, hero_test = split_dataset(hero_features, hero_labels)
    item_train, item_validation, item_test = split_dataset(item_features, item_labels)

    filtered_hero_labels = hero_train[1] + hero_validation[1] + hero_test[1]
    filtered_item_labels = item_train[1] + item_validation[1] + item_test[1]

    hero_label_to_class = build_label_mapping(filtered_hero_labels)
    item_label_to_class = build_label_mapping(filtered_item_labels)

    hero_metadata = {
        **metadata,
        "feature_columns": metadata["hero_feature_columns"],
        "label_to_class": hero_label_to_class,
        "class_to_label": {
            str(class_id): label
            for label, class_id in hero_label_to_class.items()
        },
        "num_class": len(hero_label_to_class),
        "model_type": "hero_recommendation",
    }
    item_metadata = {
        **metadata,
        "feature_columns": metadata["item_feature_columns"],
        "label_to_class": item_label_to_class,
        "class_to_label": {
            str(class_id): label
            for label, class_id in item_label_to_class.items()
        },
        "num_class": len(item_label_to_class),
        "model_type": "item_recommendation",
    }
    combined_metadata = {
        **metadata,
        "hero_label_to_class": hero_label_to_class,
        "hero_class_to_label": hero_metadata["class_to_label"],
        "item_label_to_class": item_label_to_class,
        "item_class_to_label": item_metadata["class_to_label"],
        "hero_num_class": len(hero_label_to_class),
        "item_num_class": len(item_label_to_class),
    }

    write_csv_dataset(
        output_dir / "hero" / "train.csv",
        hero_train[0],
        hero_train[1],
        hero_label_to_class,
    )
    write_csv_dataset(
        output_dir / "hero" / "validation.csv",
        hero_validation[0],
        hero_validation[1],
        hero_label_to_class,
    )
    write_csv_dataset(
        output_dir / "hero" / "test.csv",
        hero_test[0],
        hero_test[1],
        hero_label_to_class,
    )
    write_csv_dataset(
        output_dir / "item" / "train.csv",
        item_train[0],
        item_train[1],
        item_label_to_class,
    )
    write_csv_dataset(
        output_dir / "item" / "validation.csv",
        item_validation[0],
        item_validation[1],
        item_label_to_class,
    )
    write_csv_dataset(
        output_dir / "item" / "test.csv",
        item_test[0],
        item_test[1],
        item_label_to_class,
    )

    write_json(output_dir / "metadata" / "hero_feature_metadata.json", hero_metadata)
    write_json(output_dir / "metadata" / "item_feature_metadata.json", item_metadata)
    write_json(output_dir / "metadata" / "feature_metadata.json", combined_metadata)


def upload_processed_outputs(output_dir: Path, stats: PreprocessStats) -> None:
    if not settings.sagemaker_bucket:
        raise ValueError("SAGEMAKER_BUCKET is not configured.")

    s3_client = boto3.client("s3", region_name=settings.aws_region)

    for path in sorted(output_dir.rglob("*")):
        if not path.is_file():
            continue

        relative_path = path.relative_to(output_dir).as_posix()
        key = f"{PROCESSED_S3_PREFIX}/{relative_path}"

        s3_client.upload_file(
            Filename=str(path),
            Bucket=settings.sagemaker_bucket,
            Key=key,
        )

        stats.uploaded_s3_paths.append(f"s3://{settings.sagemaker_bucket}/{key}")


def print_stats(stats: PreprocessStats) -> None:
    print("Preprocessing/export finished.")
    print(f"Raw matches read: {stats.raw_matches_read}")
    print(f"Raw players read: {stats.raw_players_read}")
    print(f"Hero training rows: {stats.hero_training_rows}")
    print(f"Item training rows: {stats.item_training_rows}")

    if stats.skipped_rows:
        print("Skipped rows:")
        for reason, count in sorted(stats.skipped_rows.items()):
            print(f"  {reason}: {count}")

    print("S3 output paths:")
    for path in stats.uploaded_s3_paths:
        print(f"  {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit-matches", type=int, default=None)
    parser.add_argument("--output-dir", type=Path, default=LOCAL_OUTPUT_DIR)
    parser.add_argument("--skip-s3-upload", action="store_true")

    args = parser.parse_args()

    stats = PreprocessStats()

    heroes, items = load_postgres_metadata()
    metadata = build_metadata(heroes=heroes, items=items)
    matches_by_id, players_by_match_id = load_raw_data(
        limit_matches=args.limit_matches,
        stats=stats,
    )

    hero_features, hero_labels, item_features, item_labels = build_datasets(
        matches_by_id=matches_by_id,
        players_by_match_id=players_by_match_id,
        metadata=metadata,
        stats=stats,
    )

    write_processed_outputs(
        output_dir=args.output_dir,
        metadata=metadata,
        hero_features=hero_features,
        hero_labels=hero_labels,
        item_features=item_features,
        item_labels=item_labels,
    )

    if not args.skip_s3_upload:
        upload_processed_outputs(args.output_dir, stats)

    print_stats(stats)


if __name__ == "__main__":
    main()
