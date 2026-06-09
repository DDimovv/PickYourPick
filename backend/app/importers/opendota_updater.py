from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests
from pymongo import UpdateOne
from pymongo.database import Database

from app.core.config import settings


class OpenDotaUpdater:
    def __init__(self) -> None:
        self.base_url = settings.opendota_base_url.rstrip("/")

    def run_daily_update(
        self,
        mongo_db: Database,
    ) -> dict[str, Any]:
        started_at = datetime.now(timezone.utc)

        run_document = {
            "started_at": started_at,
            "finished_at": None,
            "status": "running",
            "public_matches_upserted": 0,
            "match_details_upserted": 0,
            "errors": [],
        }

        run_result = mongo_db["daily_update_runs"].insert_one(run_document)
        run_id = run_result.inserted_id

        errors: list[str] = []

        try:
            public_matches = self.fetch_public_matches()

            public_upserted = self.upsert_public_matches(
                mongo_db=mongo_db,
                public_matches=public_matches,
            )

            match_ids = [
                int(match["match_id"])
                for match in public_matches
                if "match_id" in match
            ]

            details_upserted = self.fetch_and_store_match_details(
                mongo_db=mongo_db,
                match_ids=match_ids,
                max_matches=settings.opendota_max_full_matches_per_update,
                errors=errors,
            )

            finished_at = datetime.now(timezone.utc)

            status = "success" if not errors else "partial_success"

            mongo_db["daily_update_runs"].update_one(
                {"_id": run_id},
                {
                    "$set": {
                        "finished_at": finished_at,
                        "status": status,
                        "public_matches_upserted": public_upserted,
                        "match_details_upserted": details_upserted,
                        "errors": errors,
                    }
                },
            )

            return {
                "status": status,
                "public_matches_upserted": public_upserted,
                "match_details_upserted": details_upserted,
                "errors": errors,
            }

        except Exception as error:
            finished_at = datetime.now(timezone.utc)

            mongo_db["daily_update_runs"].update_one(
                {"_id": run_id},
                {
                    "$set": {
                        "finished_at": finished_at,
                        "status": "failed",
                        "errors": [str(error)],
                    },
                },
            )

            raise

    def fetch_public_matches(self) -> list[dict[str, Any]]:
        url = f"{self.base_url}/publicMatches"

        response = requests.get(
            url,
            timeout=30,
        )
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, list):
            raise ValueError("OpenDota /publicMatches did not return a list.")

        return data

    def fetch_match_details(
        self,
        match_id: int,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/matches/{match_id}"

        response = requests.get(
            url,
            timeout=60,
        )
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            raise ValueError(
                f"OpenDota /matches/{match_id} did not return an object."
            )

        return data

    def upsert_public_matches(
        self,
        mongo_db: Database,
        public_matches: list[dict[str, Any]],
    ) -> int:
        operations = []
        fetched_at = datetime.now(timezone.utc)

        for match in public_matches:
            match_id = match.get("match_id")

            if match_id is None:
                continue

            document = {
                **match,
                "match_id": int(match_id),
                "source": "opendota",
                "fetched_at": fetched_at,
            }

            operations.append(
                UpdateOne(
                    {"match_id": int(match_id)},
                    {
                        "$set": document,
                        "$setOnInsert": {
                            "created_at": fetched_at,
                        },
                    },
                    upsert=True,
                )
            )

        if not operations:
            return 0

        result = mongo_db["opendota_public_matches"].bulk_write(
            operations,
            ordered=False,
        )

        return result.upserted_count + result.modified_count

    def fetch_and_store_match_details(
        self,
        mongo_db: Database,
        match_ids: list[int],
        max_matches: int,
        errors: list[str],
    ) -> int:
        stored_count = 0

        for match_id in match_ids[:max_matches]:
            already_exists = mongo_db["opendota_match_details"].find_one(
                {"match_id": match_id},
                {"_id": 1},
            )

            if already_exists:
                continue

            try:
                match_details = self.fetch_match_details(match_id)

                now = datetime.now(timezone.utc)

                mongo_db["opendota_match_details"].update_one(
                    {"match_id": match_id},
                    {
                        "$set": {
                            **match_details,
                            "match_id": match_id,
                            "source": "opendota",
                            "fetched_at": now,
                        },
                        "$setOnInsert": {
                            "created_at": now,
                        },
                    },
                    upsert=True,
                )

                stored_count += 1

            except requests.HTTPError as error:
                errors.append(
                    f"match_id={match_id}: {str(error)}"
                )

                continue

        return stored_count


opendota_updater = OpenDotaUpdater()