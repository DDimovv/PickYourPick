from app.core.mongo_database import create_mongo_indexes, get_mongo_db
from app.importers.opendota_updater import opendota_updater


def main() -> None:
    create_mongo_indexes()

    mongo_db = get_mongo_db()

    result = opendota_updater.run_daily_update(
        mongo_db=mongo_db,
    )

    print("Daily OpenDota update finished.")
    print(result)


if __name__ == "__main__":
    main()