import argparse
from pathlib import Path

import boto3

from app.core.config import settings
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        choices=["local", "s3", "demo"],
        default=settings.data_source,
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(settings.data_dir),
        help="Directory containing Kaggle CSV files.",
    )
    parser.add_argument("--s3-bucket", default=settings.s3_bucket)
    parser.add_argument("--s3-prefix", default=settings.s3_kaggle_prefix)
    parser.add_argument("--s3-download-dir", type=Path, default=Path(settings.s3_download_dir))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--enrich-item-costs",
        action="store_true",
        help="Fetch OpenDota item constants and update item cost/category metadata.",
    )
    return parser.parse_args()


def download_s3_dataset(args: argparse.Namespace) -> Path:
    if not args.s3_bucket:
        raise ValueError("--s3-bucket or S3_BUCKET is required for --source s3.")

    s3_client = boto3.client("s3", region_name=settings.aws_region)
    args.s3_download_dir.mkdir(parents=True, exist_ok=True)

    for file_name in KAGGLE_FILENAMES:
        key = "/".join(part.strip("/") for part in [args.s3_prefix, file_name] if part)
        destination = args.s3_download_dir / file_name
        s3_client.download_file(args.s3_bucket, key, str(destination))
        print(f"Downloaded s3://{args.s3_bucket}/{key} to {destination}")

    return args.s3_download_dir


def resolve_data_dir(args: argparse.Namespace) -> Path:
    if args.source == "s3":
        return download_s3_dataset(args)

    return args.data_dir


def print_metadata_stats(label: str, inserted: int, updated: int, skipped: int, total: int) -> None:
    print(
        f"{label}: inserted={inserted}, updated={updated}, "
        f"skipped={skipped}, total={total}"
    )


def print_raw_stats(label: str, upserted: int, updated: int, skipped: int, total: int) -> None:
    print(
        f"{label}: upserted={upserted}, updated={updated}, "
        f"skipped={skipped}, total={total}"
    )


def main() -> None:
    args = parse_args()

    create_postgres_tables()
    create_mongo_indexes()

    if args.source == "demo":
        with PostgresSessionLocal() as postgres_db:
            heroes_count, items_count = seed_demo_metadata(postgres_db)

        print("Demo metadata seed finished.")
        print(f"Demo heroes seeded: {heroes_count}")
        print(f"Demo items seeded: {items_count}")
        return

    data_dir = resolve_data_dir(args)
    match_csv_path = resolve_dataset_file(data_dir, KAGGLE_MATCH_FILE)
    players_csv_path = resolve_dataset_file(data_dir, KAGGLE_PLAYERS_FILE)
    hero_names_csv_path = resolve_dataset_file(data_dir, KAGGLE_HERO_NAMES_FILE)
    item_ids_csv_path = resolve_dataset_file(data_dir, KAGGLE_ITEM_IDS_FILE)

    item_cost_enrichment_stats: ItemCostEnrichmentStats | None = None

    with PostgresSessionLocal() as postgres_db:
        hero_stats = import_hero_names_csv(
            postgres_db=postgres_db,
            csv_path=hero_names_csv_path,
        )
        item_stats = import_item_ids_csv(
            postgres_db=postgres_db,
            csv_path=item_ids_csv_path,
        )

        if args.enrich_item_costs:
            item_cost_enrichment_stats = enrich_item_costs_from_opendota(
                postgres_db=postgres_db,
            )

    mongo_db = get_mongo_db()
    match_stats = import_match_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path=match_csv_path,
        limit=args.limit,
    )
    player_stats = import_players_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path=players_csv_path,
        limit=args.limit,
    )

    print("CSV import finished.")
    print_metadata_stats("Heroes", **hero_stats.__dict__)
    print_metadata_stats("Items", **item_stats.__dict__)
    print_raw_stats("Matches", **match_stats.__dict__)
    print_raw_stats("Players", **player_stats.__dict__)

    if item_cost_enrichment_stats is not None:
        print_enrichment_stats(item_cost_enrichment_stats)


if __name__ == "__main__":
    main()
