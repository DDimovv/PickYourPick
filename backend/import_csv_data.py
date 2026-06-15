import argparse
from pathlib import Path

from app.core.mongo_database import create_mongo_indexes, get_mongo_db
from app.core.postgres_database import (
    PostgresSessionLocal,
    create_postgres_tables,
)
from app.importers.demo_seed_data import seed_demo_metadata
from app.importers.enrich_opendota_metadata import (
    ItemCostEnrichmentStats,
    enrich_item_costs_from_opendota,
    print_enrichment_stats,
)
from app.importers.kaggle_csv_importer import (
    KAGGLE_FILENAMES,
    KAGGLE_HERO_NAMES_FILE,
    KAGGLE_ITEM_IDS_FILE,
    KAGGLE_MATCH_FILE,
    KAGGLE_PLAYERS_FILE,
    import_hero_names_csv,
    import_item_ids_csv,
    import_match_csv_to_mongo,
    import_players_csv_to_mongo,
    resolve_dataset_file,
)


def resolve_csv_path(
    data_dir: Path,
    primary_name: str,
    aliases: list[str],
) -> Path:
    for file_name in [primary_name, *aliases]:
        path = data_dir / file_name

        if path.exists():
            return path

    return data_dir / primary_name


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Directory containing Kaggle CSV files.",
    )
    parser.add_argument(
        "--enrich-item-costs",
        action="store_true",
        help="Fetch OpenDota item constants and update item cost/category metadata.",
    )

    args = parser.parse_args()

    create_postgres_tables()
    create_mongo_indexes()

    mongo_db = get_mongo_db()
    data_dir = resolve_data_dir(args)

    if source == "demo":
        with PostgresSessionLocal() as postgres_db:
            heroes_count, items_count = seed_demo_metadata(postgres_db)

        print("Demo metadata seed finished.")
        print(f"Demo heroes seeded: {heroes_count}")
        print(f"Demo items seeded: {items_count}")
        return

    if data_dir is None:
        raise RuntimeError("Resolved data directory is missing.")

    match_csv_path = resolve_dataset_file(data_dir, KAGGLE_MATCH_FILE)
    players_csv_path = resolve_dataset_file(data_dir, KAGGLE_PLAYERS_FILE)
    hero_names_csv_path = resolve_dataset_file(data_dir, KAGGLE_HERO_NAMES_FILE)
    item_ids_csv_path = resolve_dataset_file(data_dir, KAGGLE_ITEM_IDS_FILE)

    heroes_csv_path = resolve_csv_path(
        data_dir=args.data_dir,
        primary_name="hero_names.csv",
        aliases=["heroes.csv"],
    )
    items_csv_path = resolve_csv_path(
        data_dir=args.data_dir,
        primary_name="item_ids.csv",
        aliases=["items.csv"],
    )
    matches_csv_path = resolve_csv_path(
        data_dir=args.data_dir,
        primary_name="match.csv",
        aliases=["matches.csv"],
    )
    demo_heroes_count = 0
    demo_items_count = 0
    item_cost_enrichment_stats: ItemCostEnrichmentStats | None = None

    with PostgresSessionLocal() as postgres_db:
        hero_stats = import_hero_names_csv(
            postgres_db=postgres_db,
            csv_path=str(heroes_csv_path),
        )

        items_count = import_items_csv(
            postgres_db=postgres_db,
            csv_path=str(items_csv_path),
        )

        if args.enrich_item_costs:
            item_cost_enrichment_stats = enrich_item_costs_from_opendota(
                postgres_db=postgres_db,
            )

        if not heroes_csv_path.exists() and not items_csv_path.exists():
            demo_heroes_count, demo_items_count = seed_demo_metadata(
                postgres_db=postgres_db,
            )

    matches_count = import_matches_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path=str(matches_csv_path),
    )

    print("CSV import finished.")
    print(f"Heroes imported: {heroes_count}")
    print(f"Items imported: {items_count}")
    print(f"Demo heroes seeded: {demo_heroes_count}")
    print(f"Demo items seeded: {demo_items_count}")
    print(f"Matches imported into MongoDB: {matches_count}")

    if item_cost_enrichment_stats is not None:
        print_enrichment_stats(item_cost_enrichment_stats)


if __name__ == "__main__":
    main()
