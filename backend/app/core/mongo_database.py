from time import sleep

from pymongo import ASCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import settings


mongo_client = MongoClient(
    settings.mongo_database_url,
    serverSelectionTimeoutMS=5000,
)

mongo_database = mongo_client[settings.mongo_database_name]


def get_mongo_db() -> Database:
    return mongo_database


def create_mongo_indexes() -> None:
    last_error: PyMongoError | None = None

    for attempt in range(1, 11):
        try:
            mongo_database["kaggle_matches_raw"].create_index(
                [("match_id", ASCENDING)],
                unique=True,
                sparse=True,
            )

            mongo_database["kaggle_matches_raw"].create_index(
                [("_kaggle_row_hash", ASCENDING)],
                unique=True,
                sparse=True,
            )

            mongo_database["kaggle_players_raw"].create_index(
                [
                    ("match_id", ASCENDING),
                    ("player_slot", ASCENDING),
                ],
                unique=True,
                sparse=True,
            )

            mongo_database["kaggle_players_raw"].create_index(
                [("_kaggle_row_hash", ASCENDING)],
                unique=True,
                sparse=True,
            )

            mongo_database["opendota_public_matches"].create_index(
                [("match_id", ASCENDING)],
                unique=True,
            )

            mongo_database["opendota_match_details"].create_index(
                [("match_id", ASCENDING)],
                unique=True,
            )

            mongo_database["recommendation_logs"].create_index(
                [("created_at", ASCENDING)],
            )

            mongo_database["daily_update_runs"].create_index(
                [("started_at", ASCENDING)],
            )

            return
        except PyMongoError as error:
            last_error = error

            if attempt == 10:
                break

            sleep(3)

    if last_error is not None:
        raise last_error


def check_mongo_connection() -> None:
    mongo_database.command("ping")
