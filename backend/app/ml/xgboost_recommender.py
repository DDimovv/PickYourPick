from __future__ import annotations

import logging

from app.core.config import settings
from app.core.exceptions import ModelUnavailableError
from app.ml.feature_runtime import feature_runtime
from app.ml.sagemaker_predictor import sagemaker_predictor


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
        top_n: int = 3,
    ) -> list[str]:
        try:
            metadata = feature_runtime.load_metadata()

            feature_row = feature_runtime.build_hero_row(
                allied_hero_ids=allied_hero_ids,
                enemy_hero_ids=enemy_hero_ids,
            )

            probabilities = sagemaker_predictor.predict_probabilities(
                endpoint_name=settings.hero_endpoint_name,
                feature_row=feature_row,
            )

            class_to_label = metadata["hero_class_to_label"]
            already_picked = set(allied_hero_ids + enemy_hero_ids)

            ranked = sorted(
                enumerate(probabilities),
                key=lambda pair: pair[1],
                reverse=True,
            )

            recommendations = []

            for class_index, _ in ranked:
                hero_id = class_to_label.get(str(class_index))

                if hero_id is None:
                    continue

                if hero_id in already_picked:
                    continue

                recommendations.append(hero_id)

                if len(recommendations) == top_n:
                    break

            if not recommendations:
                raise ModelUnavailableError("No hero recommendations available.")

            return recommendations
        except Exception as error:
            self._handle_model_error(error, "hero")
            return self._fallback_heroes(
                allied_hero_ids=allied_hero_ids,
                enemy_hero_ids=enemy_hero_ids,
                top_n=top_n,
            )

    def recommend_item(
        self,
        hero_id: str,
        enemy_hero_ids: list[str],
        current_items: list[str],
        minute: int,
        gold: int,
    ) -> str:
        try:
            metadata = feature_runtime.load_metadata()

            feature_row = feature_runtime.build_item_row(
                hero_id=hero_id,
                enemy_hero_ids=enemy_hero_ids,
                current_items=current_items,
                minute=minute,
                gold=gold,
            )

            probabilities = sagemaker_predictor.predict_probabilities(
                endpoint_name=settings.item_endpoint_name,
                feature_row=feature_row,
            )

            class_to_label = metadata["item_class_to_label"]

            current_item_set = {
                item.strip().lower()
                for item in current_items
            }

            ranked = sorted(
                enumerate(probabilities),
                key=lambda pair: pair[1],
                reverse=True,
            )

            for class_index, _ in ranked:
                item_name = class_to_label.get(str(class_index))

                if item_name is None:
                    continue

                if item_name in current_item_set:
                    continue

                return item_name

            raise ModelUnavailableError("No item recommendation available.")
        except Exception as error:
            self._handle_model_error(error, "item")
            return self._fallback_item(
                current_items=current_items,
                minute=minute,
                gold=gold,
            )

    def _handle_model_error(
        self,
        error: Exception,
        recommendation_type: str,
    ) -> None:
        if not settings.enable_local_recommender_fallback:
            if isinstance(error, ModelUnavailableError):
                raise error

            raise ModelUnavailableError(
                f"{recommendation_type.title()} model unavailable: {error}"
            ) from error

        logger.warning(
            "Using local %s recommendation fallback: %s",
            recommendation_type,
            error,
        )

    def _fallback_heroes(
        self,
        allied_hero_ids: list[str],
        enemy_hero_ids: list[str],
        top_n: int,
    ) -> list[str]:
        already_picked = set(allied_hero_ids + enemy_hero_ids)

        recommendations = [
            hero_id
            for hero_id in FALLBACK_HERO_IDS
            if hero_id not in already_picked
        ][:top_n]

        if not recommendations:
            raise ModelUnavailableError("No fallback hero recommendations available.")

        return recommendations

    def _fallback_item(
        self,
        current_items: list[str],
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
            if item_name not in current_item_set:
                return item_name

        for item_names in FALLBACK_ITEMS_BY_PHASE.values():
            for item_name in item_names:
                if item_name not in current_item_set:
                    return item_name

        raise ModelUnavailableError("No fallback item recommendation available.")


xgboost_recommender = XGBoostRecommender()
