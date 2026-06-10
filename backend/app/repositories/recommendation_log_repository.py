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
        result: dict[str, Any] | None = None,
        status: str = "completed",
    ) -> str:
        document = {
            "request_type": request_type,
            "payload": payload,
            "result": result,
            "created_at": datetime.now(timezone.utc),
            "status": status,
        }

        inserted_result = mongo_db[self.collection_name].insert_one(document)

        return str(inserted_result.inserted_id)


recommendation_log_repository = RecommendationLogRepository()