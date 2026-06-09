from app.core.mongo_database import create_mongo_indexes, get_mongo_db
from app.core.postgres_database import (
    PostgresSessionLocal,
    create_postgres_tables,
)
from app.importers.kaggle_csv_importer import (
    import_heroes_csv,
    import_items_csv,
    import_matches_csv_to_mongo,
)


def main() -> None:
    create_postgres_tables()
    create_mongo_indexes()

    mongo_db = get_mongo_db()

    with PostgresSessionLocal() as postgres_db:
        heroes_count = import_heroes_csv(
            postgres_db=postgres_db,
            csv_path="data/heroes.csv",
        )

        items_count = import_items_csv(
            postgres_db=postgres_db,
            csv_path="data/items.csv",
        )

    matches_count = import_matches_csv_to_mongo(
        mongo_db=mongo_db,
        csv_path="data/matches.csv",
    )

    print("CSV import finished.")
    print(f"Heroes imported: {heroes_count}")
    print(f"Items imported: {items_count}")
    print(f"Matches imported into MongoDB: {matches_count}")


if __name__ == "__main__":
    main()