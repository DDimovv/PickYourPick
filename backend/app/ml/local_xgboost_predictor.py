from __future__ import annotations

from pathlib import Path

import xgboost as xgb

from app.core.config import settings
from app.core.exceptions import ModelUnavailableError


class LocalXGBoostPredictor:
    def __init__(self) -> None:
        self._hero_model: xgb.Booster | None = None
        self._item_model: xgb.Booster | None = None

    def predict_hero_probabilities(self, feature_row: list[float]) -> list[float]:
        return self._predict_probabilities(
            model=self._load_hero_model(),
            feature_row=feature_row,
            model_name="hero",
        )

    def predict_item_probabilities(self, feature_row: list[float]) -> list[float]:
        return self._predict_probabilities(
            model=self._load_item_model(),
            feature_row=feature_row,
            model_name="item",
        )

    def _load_hero_model(self) -> xgb.Booster:
        if self._hero_model is None:
            self._hero_model = self._load_model("hero_model.xgb")

        return self._hero_model

    def _load_item_model(self) -> xgb.Booster:
        if self._item_model is None:
            self._item_model = self._load_model("item_model.xgb")

        return self._item_model

    def _load_model(self, file_name: str) -> xgb.Booster:
        model_path = Path(settings.local_ml_artifact_dir) / file_name

        if not model_path.exists():
            raise ModelUnavailableError(f"Local XGBoost model not found: {model_path}")

        booster = xgb.Booster()
        booster.load_model(str(model_path))
        return booster

    def _predict_probabilities(
        self,
        model: xgb.Booster,
        feature_row: list[float],
        model_name: str,
    ) -> list[float]:
        if not feature_row:
            raise ModelUnavailableError(f"Empty {model_name} feature row.")

        dmatrix = xgb.DMatrix([feature_row])
        predictions = model.predict(dmatrix)

        if predictions.size == 0:
            raise ModelUnavailableError(f"Empty {model_name} model response.")

        return [float(value) for value in predictions.reshape(-1)]


local_xgboost_predictor = LocalXGBoostPredictor()
