from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database


class RecommendationLogRepository:
    collection_name = "recommendation_logs"

    def create_log(
        self,
        mongo_db: Database,
        request_type: str,
        payload: dict[str, Any],
    ) -> str:
        document = {
            "request_type": request_type,
            "payload": payload,
            "created_at": datetime.now(timezone.utc),
            "status": "received",
        }

        result = mongo_db[self.collection_name].insert_one(document)

        return str(result.inserted_id)


recommendation_log_repository = RecommendationLogRepository()