from pathlib import Path

from app.core.mongo_database import create_mongo_indexes, get_mongo_db
from app.core.postgres_database import (
    PostgresSessionLocal,
    create_postgres_tables,
)
from app.importers.demo_seed_data import seed_demo_metadata
from app.importers.kaggle_csv_importer import (
    import_heroes_csv,
    import_items_csv,
    import_matches_csv_to_mongo,
)


def main() -> None:
    create_postgres_tables()
    create_mongo_indexes()

    mongo_db = get_mongo_db()

    heroes_csv_path = "data/heroes.csv"
    items_csv_path = "data/items.csv"
    matches_csv_path = "data/matches.csv"
    demo_heroes_count = 0
    demo_items_count = 0

    with PostgresSessionLocal() as postgres_db:
        heroes_count = import_heroes_csv(
            postgres_db=postgres_db,
            csv_path=heroes_csv_path,
        )

        items_count = import_items_csv(
            postgres_db=postgres_db,
            csv_path=items_csv_path,
        )

        if not Path(heroes_csv_path).exists() and not Path(items_csv_path).exists():
            demo_heroes_count, demo_items_count = seed_demo_metadata(
                postgres_db=postgres_db,
            )

    matches_count = import_matches_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path=matches_csv_path,
    )

    print("CSV import finished.")
    print(f"Heroes imported: {heroes_count}")
    print(f"Items imported: {items_count}")
    print(f"Demo heroes seeded: {demo_heroes_count}")
    print(f"Demo items seeded: {demo_items_count}")
    print(f"Matches imported into MongoDB: {matches_count}")


if __name__ == "__main__":
    main()
