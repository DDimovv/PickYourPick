from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.model_selection import train_test_split


def normalize_name(value: Any) -> str:
    if value is None:
        return ""

    return str(value).strip().lower().replace("_", " ")


def safe_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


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


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []

    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            rows.append(json.loads(line))

    return rows


def build_metadata(
    heroes: list[dict[str, Any]],
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    hero_ids = sorted(
        {
            str(hero["opendota_hero_id"])
            for hero in heroes
            if hero.get("opendota_hero_id") is not None
        },
        key=lambda value: int(value),
    )

    hero_name_to_id = {
        normalize_name(hero["name"]): str(hero["opendota_hero_id"])
        for hero in heroes
        if hero.get("name") and hero.get("opendota_hero_id") is not None
    }

    hero_id_to_name = {
        str(hero["opendota_hero_id"]): normalize_name(hero["name"])
        for hero in heroes
        if hero.get("name") and hero.get("opendota_hero_id") is not None
    }

    item_names = sorted(
        {
            normalize_name(item["name"])
            for item in items
            if item.get("name")
        }
    )

    hero_feature_columns = (
        [f"ally_hero_{hero_id}" for hero_id in hero_ids]
        + [f"enemy_hero_{hero_id}" for hero_id in hero_ids]
    )

    item_feature_columns = (
        [f"hero_{hero_id}" for hero_id in hero_ids]
        + [f"enemy_hero_{hero_id}" for hero_id in hero_ids]
        + [f"current_item_{item_name}" for item_name in item_names]
        + ["minute", "gold"]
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
        "hero_name_to_id": hero_name_to_id,
        "hero_id_to_name": hero_id_to_name,
        "item_names": item_names,
        "hero_feature_columns": hero_feature_columns,
        "item_feature_columns": item_feature_columns,
        "hero_label_to_class": {},
        "hero_class_to_label": {},
        "item_label_to_class": {},
        "item_class_to_label": {},
    }


def extract_players(match: dict[str, Any]) -> list[dict[str, Any]]:
    players = match.get("players", [])

    if not isinstance(players, list):
        return []

    radiant_win = bool(match.get("radiant_win"))
    cleaned = []

    for player in players:
        hero_id = safe_int(player.get("hero_id"))
        player_slot = safe_int(player.get("player_slot"))

        if hero_id is None or player_slot is None:
            continue

        is_radiant = player_slot < 128

        if "win" in player:
            won = bool(player["win"])
        else:
            won = radiant_win == is_radiant

        cleaned.append(
            {
                **player,
                "hero_id": str(hero_id),
                "is_radiant": is_radiant,
                "won": won,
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


def build_item_row(
    hero_id: str,
    enemy_hero_ids: list[str],
    current_items: list[str],
    minute: int,
    gold: int,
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

    bucket_column = f"minute_bucket_{get_minute_bucket(minute)}"
    row[bucket_column] = 1.0

    return [row[column] for column in metadata["item_feature_columns"]]


def build_label_mapping(labels: list[str]) -> dict[str, int]:
    unique_labels = sorted(set(labels))

    return {
        label: index
        for index, label in enumerate(unique_labels)
    }


def write_dataset(
    features: list[list[float]],
    labels: list[str],
    label_to_class: dict[str, int],
    feature_columns: list[str],
    train_path: Path,
    validation_path: Path,
) -> None:
    if len(features) < 50:
        raise ValueError(f"Not enough examples. Found {len(features)}.")

    label_counts = Counter(labels)

    filtered_features = []
    filtered_labels = []

    for row, label in zip(features, labels):
        if label_counts[label] >= 2:
            filtered_features.append(row)
            filtered_labels.append(label)

    encoded_labels = [
        label_to_class[label]
        for label in filtered_labels
    ]

    train_rows, validation_rows, train_labels, validation_labels = train_test_split(
        filtered_features,
        encoded_labels,
        test_size=0.2,
        random_state=42,
        stratify=encoded_labels,
    )

    train_df = pd.DataFrame(train_rows, columns=feature_columns)
    train_df.insert(0, "label", train_labels)

    validation_df = pd.DataFrame(validation_rows, columns=feature_columns)
    validation_df.insert(0, "label", validation_labels)

    train_df.to_csv(train_path, index=False, header=False)
    validation_df.to_csv(validation_path, index=False, header=False)


def build_datasets(
    matches: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> tuple[list[list[float]], list[str], list[list[float]], list[str]]:
    hero_features = []
    hero_labels = []

    item_features = []
    item_labels = []

    known_items = set(metadata["item_names"])

    for match in matches:
        players = extract_players(match)

        if len(players) < 10:
            continue

        for target_player in players:
            if not target_player["won"]:
                continue

            target_hero_id = target_player["hero_id"]
            target_is_radiant = target_player["is_radiant"]

            allied_ids = []
            enemy_ids = []

            for other in players:
                other_hero_id = other["hero_id"]

                if other_hero_id == target_hero_id:
                    continue

                if other["is_radiant"] == target_is_radiant:
                    allied_ids.append(other_hero_id)
                else:
                    enemy_ids.append(other_hero_id)

            hero_features.append(
                build_hero_row(allied_ids, enemy_ids, metadata)
            )
            hero_labels.append(target_hero_id)

        for player in players:
            hero_id = player["hero_id"]
            is_radiant = player["is_radiant"]

            enemy_ids = [
                other["hero_id"]
                for other in players
                if other["is_radiant"] != is_radiant
            ]

            purchase_log = player.get("purchase_log", [])

            if not isinstance(purchase_log, list):
                continue

            sorted_purchases = sorted(
                purchase_log,
                key=lambda event: safe_int(event.get("time")) or 0,
            )

            current_items = []

            for event in sorted_purchases:
                item_name = normalize_name(event.get("key"))
                purchase_time = safe_int(event.get("time"))

                if not item_name or item_name not in known_items:
                    continue

                if purchase_time is None:
                    continue

                minute = max(0, purchase_time // 60)
                gold_estimate = max(0, 600 + minute * 350)

                item_features.append(
                    build_item_row(
                        hero_id=hero_id,
                        enemy_hero_ids=enemy_ids,
                        current_items=current_items,
                        minute=minute,
                        gold=gold_estimate,
                        metadata=metadata,
                    )
                )
                item_labels.append(item_name)

                current_items.append(item_name)

    return hero_features, hero_labels, item_features, item_labels


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument("--input-dir", type=str, default="/opt/ml/processing/input")
    parser.add_argument("--output-dir", type=str, default="/opt/ml/processing/output")

    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    matches = read_jsonl(input_dir / "matches.jsonl")
    heroes = read_json(input_dir / "heroes.json")
    items = read_json(input_dir / "items.json")

    metadata = build_metadata(heroes, items)

    hero_features, hero_labels, item_features, item_labels = build_datasets(
        matches=matches,
        metadata=metadata,
    )

    hero_label_to_class = build_label_mapping(hero_labels)
    item_label_to_class = build_label_mapping(item_labels)

    metadata["hero_label_to_class"] = hero_label_to_class
    metadata["hero_class_to_label"] = {
        str(class_id): label
        for label, class_id in hero_label_to_class.items()
    }

    metadata["item_label_to_class"] = item_label_to_class
    metadata["item_class_to_label"] = {
        str(class_id): label
        for label, class_id in item_label_to_class.items()
    }

    write_dataset(
        features=hero_features,
        labels=hero_labels,
        label_to_class=hero_label_to_class,
        feature_columns=metadata["hero_feature_columns"],
        train_path=output_dir / "hero_train.csv",
        validation_path=output_dir / "hero_validation.csv",
    )

    write_dataset(
        features=item_features,
        labels=item_labels,
        label_to_class=item_label_to_class,
        feature_columns=metadata["item_feature_columns"],
        train_path=output_dir / "item_train.csv",
        validation_path=output_dir / "item_validation.csv",
    )

    with (output_dir / "feature_metadata.json").open("w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2)

    print("Preprocessing finished.")
    print(f"Hero examples: {len(hero_features)}")
    print(f"Item examples: {len(item_features)}")


if __name__ == "__main__":
    main()