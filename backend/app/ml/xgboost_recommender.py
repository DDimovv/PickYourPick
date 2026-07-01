from __future__ import annotations

import logging

from app.core.exceptions import ModelUnavailableError


logger = logging.getLogger(__name__)

FALLBACK_HERO_IDS = [
    "1",
    "2",
    "5",
    "7",
    "8",
    "9",
    "11",
    "13",
    "14",
    "17",
    "21",
    "22",
    "25",
    "26",
    "31",
    "35",
    "41",
    "44",
    "53",
    "86",
    "101",
    "104",
    "106",
    "112",
    "114",
    "119",
    "120",
    "126",
    "128",
    "129",
    "135",
    "136",
    "137",
]

FALLBACK_ITEMS_BY_PHASE = {
    "early": [
        "magic wand",
        "boots of speed",
        "power treads",
        "phase boots",
        "wind lace",
    ],
    "mid": [
        "blink dagger",
        "black king bar",
        "force staff",
        "dragon lance",
        "maelstrom",
    ],
    "late": [
        "black king bar",
        "aghanim's scepter",
        "butterfly",
        "satanic",
        "scythe of vyse",
    ],
}


class XGBoostRecommender:
    def recommend_heroes(
        self,
        allied_hero_ids: list[str],
        enemy_hero_ids: list[str],
        available_hero_ids: list[str],
        top_n: int = 3,
    ) -> tuple[list[str], str]:
        recommendations = self._fallback_heroes(
            allied_hero_ids=allied_hero_ids,
            enemy_hero_ids=enemy_hero_ids,
            available_hero_ids=available_hero_ids,
            top_n=top_n,
        )
        logger.info("Hero recommendations served by local recommender.")
        return recommendations, "local_recommender"

    def recommend_item(
        self,
        hero_id: str,
        enemy_hero_ids: list[str],
        current_items: list[str],
        available_items: list[str],
        minute: int,
        gold: int,
    ) -> tuple[str, str]:
        item_name = self._fallback_item(
            current_items=current_items,
            available_items=available_items,
            minute=minute,
            gold=gold,
        )
        logger.info("Item recommendation served by local recommender.")
        return item_name, "local_recommender"

    def _fallback_heroes(
        self,
        allied_hero_ids: list[str],
        enemy_hero_ids: list[str],
        available_hero_ids: list[str],
        top_n: int,
    ) -> list[str]:
        already_picked = set(allied_hero_ids + enemy_hero_ids)

        recommendations = [
            hero_id
            for hero_id in available_hero_ids
            if hero_id not in already_picked
        ][:top_n]

        if len(recommendations) < top_n:
            recommendations.extend(
                hero_id
                for hero_id in FALLBACK_HERO_IDS
                if hero_id not in already_picked and hero_id not in recommendations
            )
            recommendations = recommendations[:top_n]

        if not recommendations:
            raise ModelUnavailableError("No hero recommendations available.")

        return recommendations

    def _fallback_item(
        self,
        current_items: list[str],
        available_items: list[str],
        minute: int,
        gold: int,
    ) -> str:
        current_item_set = {
            item.strip().lower()
            for item in current_items
        }

        if minute < 12 or gold < 1800:
            phase = "early"
        elif minute < 35 or gold < 5000:
            phase = "mid"
        else:
            phase = "late"

        for item_name in FALLBACK_ITEMS_BY_PHASE[phase]:
            if item_name in available_items and item_name not in current_item_set:
                return item_name

        for item_name in available_items:
            if item_name not in current_item_set:
                return item_name

        raise ModelUnavailableError("No item recommendation available.")


xgboost_recommender = XGBoostRecommender()
