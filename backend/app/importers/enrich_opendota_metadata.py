from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import requests
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.postgres_database import PostgresSessionLocal
from app.models.item_model import Item


logger = logging.getLogger(__name__)


@dataclass
class ItemCostEnrichmentStats:
    total_items_checked: int = 0
    items_enriched_with_cost: int = 0
    items_already_had_cost: int = 0
    items_still_missing_cost: int = 0
    items_not_matched_to_opendota_constants: int = 0
    fetch_failed: bool = False

    def as_dict(self) -> dict[str, int | bool]:
        return {
            "total_items_checked": self.total_items_checked,
            "items_enriched_with_cost": self.items_enriched_with_cost,
            "items_already_had_cost": self.items_already_had_cost,
            "items_still_missing_cost": self.items_still_missing_cost,
            "items_not_matched_to_opendota_constants": (
                self.items_not_matched_to_opendota_constants
            ),
            "fetch_failed": self.fetch_failed,
        }


def normalize_name(value: Any) -> str:
    if value is None:
        return ""

    return str(value).strip().lower().replace("_", " ")


def normalize_optional_int(value: Any) -> int | None:
    if value is None:
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def fetch_opendota_item_constants() -> dict[str, Any]:
    url = f"{settings.opendota_base_url.rstrip('/')}/constants/items"

    response = requests.get(url, timeout=30)
    response.raise_for_status()

    data = response.json()

    if not isinstance(data, dict):
        raise ValueError("OpenDota /constants/items did not return an object.")

    return data


def build_constant_indexes(
    constants: dict[str, Any],
) -> tuple[dict[int, dict[str, Any]], dict[str, dict[str, Any]]]:
    constants_by_id: dict[int, dict[str, Any]] = {}
    constants_by_name: dict[str, dict[str, Any]] = {}

    for key, metadata in constants.items():
        if not isinstance(metadata, dict):
            continue

        opendota_item_id = normalize_optional_int(metadata.get("id"))
        cost = normalize_optional_int(metadata.get("cost"))
        category = normalize_name(metadata.get("qual")) or None

        normalized_metadata = {
            "opendota_item_id": opendota_item_id,
            "cost": cost,
            "category": category,
        }

        if opendota_item_id is not None:
            constants_by_id[opendota_item_id] = normalized_metadata

        candidate_names = {
            normalize_name(key),
            normalize_name(metadata.get("dname")),
            normalize_name(metadata.get("name")),
            normalize_name(metadata.get("localized_name")),
        }

        for candidate_name in candidate_names:
            if candidate_name:
                constants_by_name[candidate_name] = normalized_metadata

    return constants_by_id, constants_by_name


def enrich_item_costs_from_opendota(
    postgres_db: Session,
    overwrite_existing: bool = False,
) -> ItemCostEnrichmentStats:
    stats = ItemCostEnrichmentStats()

    try:
        constants = fetch_opendota_item_constants()
    except Exception as error:
        stats.fetch_failed = True
        logger.warning("Could not fetch OpenDota item constants: %s", error)
        return stats

    constants_by_id, constants_by_name = build_constant_indexes(constants)
    items = postgres_db.query(Item).all()
    existing_opendota_item_ids = {
        item.opendota_item_id
        for item in items
        if item.opendota_item_id is not None
    }
    stats.total_items_checked = len(items)

    for item in items:
        if item.cost is not None and not overwrite_existing:
            stats.items_already_had_cost += 1
            continue

        metadata = None

        if item.opendota_item_id is not None:
            metadata = constants_by_id.get(item.opendota_item_id)

        if metadata is None:
            metadata = constants_by_name.get(normalize_name(item.name))

        if metadata is None:
            stats.items_not_matched_to_opendota_constants += 1
            stats.items_still_missing_cost += 1
            continue

        cost = metadata.get("cost")

        if cost is None:
            stats.items_still_missing_cost += 1
        elif overwrite_existing or item.cost is None:
            item.cost = int(cost)
            stats.items_enriched_with_cost += 1

        if item.category is None and metadata.get("category"):
            item.category = str(metadata["category"])

        metadata_item_id = metadata.get("opendota_item_id")
        if (
            item.opendota_item_id is None
            and metadata_item_id is not None
            and metadata_item_id not in existing_opendota_item_ids
        ):
            item.opendota_item_id = int(metadata_item_id)
            existing_opendota_item_ids.add(int(metadata_item_id))

    postgres_db.commit()

    return stats


def print_enrichment_stats(stats: ItemCostEnrichmentStats) -> None:
    print("OpenDota item metadata enrichment finished.")
    print(f"Total items checked: {stats.total_items_checked}")
    print(f"Items enriched with cost: {stats.items_enriched_with_cost}")
    print(f"Items already had cost: {stats.items_already_had_cost}")
    print(f"Items still missing cost: {stats.items_still_missing_cost}")
    print(
        "Items not matched to OpenDota constants: "
        f"{stats.items_not_matched_to_opendota_constants}"
    )

    if stats.fetch_failed:
        print("OpenDota constants fetch failed; import can continue with NULL costs.")


def main() -> None:
    logging.basicConfig(level=logging.INFO)

    with PostgresSessionLocal() as postgres_db:
        stats = enrich_item_costs_from_opendota(postgres_db=postgres_db)

    print_enrichment_stats(stats)


if __name__ == "__main__":
    main()
