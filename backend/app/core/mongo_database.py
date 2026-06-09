from pymongo import ASCENDING, MongoClient
from pymongo.database import Database

from app.core.config import settings

mongo_client = MongoClient(settings.mongo_database_url)
mongo_database = mongo_client[settings.mongo_database_name]

def create_mongo_indexes() -> None:
    mongo_database["kaggle_matches_raw"].create_index(
        [("match_id", ASCENDING)],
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