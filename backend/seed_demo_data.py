from app.core.mongo_database import create_mongo_indexes
from app.core.postgres_database import PostgresSessionLocal, create_postgres_tables
from app.importers.demo_seed_data import seed_demo_metadata


def main() -> None:
    create_postgres_tables()
    create_mongo_indexes()

    with PostgresSessionLocal() as postgres_db:
        heroes_count, items_count = seed_demo_metadata(postgres_db)

    print("Demo metadata seed finished.")
    print(f"Demo heroes seeded: {heroes_count}")
    print(f"Demo items seeded: {items_count}")


if __name__ == "__main__":
    main()
