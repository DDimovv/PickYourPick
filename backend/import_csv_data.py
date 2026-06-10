from __future__ import annotations

import argparse
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings
from app.core.mongo_database import create_mongo_indexes, get_mongo_db
from app.core.postgres_database import (
    PostgresSessionLocal,
    create_postgres_tables,
)
from app.importers.demo_seed_data import seed_demo_metadata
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
    parser = argparse.ArgumentParser(
        description="Import Devin Anzelmo Dota 2 Matches CSV files.",
    )

    parser.add_argument(
        "--source",
        choices=("local", "s3", "demo"),
        default=settings.data_source,
        help="Data source. Defaults to DATA_SOURCE.",
    )
    parser.add_argument(
        "--data-dir",
        default=settings.data_dir,
        help="Local directory containing match.csv, players.csv, hero_names.csv, item_ids.csv.",
    )
    parser.add_argument(
        "--s3-bucket",
        default=settings.s3_bucket or settings.sagemaker_bucket,
        help="S3 bucket containing the Kaggle CSV files.",
    )
    parser.add_argument(
        "--s3-prefix",
        default=settings.s3_kaggle_prefix,
        help="S3 prefix containing the Kaggle CSV files.",
    )
    parser.add_argument(
        "--download-dir",
        default=settings.s3_download_dir,
        help="Temporary local directory for downloaded S3 CSV files.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit match.csv and players.csv rows for quick import tests.",
    )

    return parser.parse_args()


def download_s3_data(
    bucket: str,
    prefix: str,
    download_dir: str,
) -> Path:
    if not bucket:
        raise ValueError("S3 import requires --s3-bucket or S3_BUCKET/SAGEMAKER_BUCKET.")

    destination_dir = Path(download_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)

    clean_prefix = prefix.strip("/")
    s3_client = boto3.client("s3", region_name=settings.aws_region)

    for filename in KAGGLE_FILENAMES:
        key = f"{clean_prefix}/{filename}" if clean_prefix else filename
        destination_path = destination_dir / filename

        try:
            s3_client.download_file(
                Bucket=bucket,
                Key=key,
                Filename=str(destination_path),
            )
        except ClientError as error:
            error_code = error.response.get("Error", {}).get("Code")

            if error_code in {"404", "NoSuchKey", "NotFound"}:
                raise FileNotFoundError(
                    f"Required S3 object not found: s3://{bucket}/{key}"
                ) from error

            raise

        print(f"Downloaded s3://{bucket}/{key} to {destination_path}")

    return destination_dir


def resolve_data_dir(args: argparse.Namespace) -> Path | None:
    source = args.source.strip().lower()

    if source == "demo":
        return None

    if source == "local":
        return Path(args.data_dir)

    if source == "s3":
        return download_s3_data(
            bucket=args.s3_bucket,
            prefix=args.s3_prefix,
            download_dir=args.download_dir,
        )

    raise ValueError(f"Unsupported data source: {args.source}")


def print_metadata_stats(label: str, inserted: int, updated: int, skipped: int, total: int) -> None:
    print(f"{label} inserted: {inserted}")
    print(f"{label} updated/skipped: {updated}/{skipped}")
    print(f"Total {label.lower()} in PostgreSQL: {total}")


def print_raw_stats(label: str, upserted: int, updated: int, skipped: int, total: int) -> None:
    print(f"{label} upserted: {upserted}")
    print(f"{label} updated/skipped: {updated}/{skipped}")
    print(f"Total documents in {label}: {total}")


def main() -> None:
    args = parse_args()
    source = args.source.strip().lower()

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

    with PostgresSessionLocal() as postgres_db:
        hero_stats = import_hero_names_csv(
            postgres_db=postgres_db,
            csv_path=hero_names_csv_path,
        )
        item_stats = import_item_ids_csv(
            postgres_db=postgres_db,
            csv_path=item_ids_csv_path,
        )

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

    print("Kaggle Dota 2 Matches import finished.")
    print(f"Data source: {source}")
    print(f"Data directory: {data_dir}")
    print(f"Row limit: {args.limit if args.limit is not None else 'none'}")
    print_metadata_stats("Heroes", **hero_stats.__dict__)
    print_metadata_stats("Items", **item_stats.__dict__)
    print_raw_stats("kaggle_matches_raw", **match_stats.__dict__)
    print_raw_stats("kaggle_players_raw", **player_stats.__dict__)


if __name__ == "__main__":
    main()
