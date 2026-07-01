from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd
import xgboost as xgb


DEFAULT_INPUT_DIR = Path("ml_outputs")
DEFAULT_ARTIFACT_DIR = Path("app/ml/local_artifacts")


def load_dataset(path: Path) -> tuple[pd.Series, pd.DataFrame]:
    if not path.exists():
        raise FileNotFoundError(f"Missing training dataset: {path}")

    dataframe = pd.read_csv(path, header=None)

    if dataframe.shape[1] < 2:
        raise ValueError(f"Dataset must include label and features: {path}")

    labels = dataframe.iloc[:, 0].astype(int)
    features = dataframe.iloc[:, 1:]
    return labels, features


def load_metadata(input_dir: Path) -> dict:
    metadata_path = input_dir / "metadata" / "feature_metadata.json"

    if not metadata_path.exists():
        raise FileNotFoundError(f"Missing feature metadata: {metadata_path}")

    with metadata_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def train_model(
    train_path: Path,
    validation_path: Path,
    num_class: int,
    output_path: Path,
) -> None:
    y_train, x_train = load_dataset(train_path)
    y_validation, x_validation = load_dataset(validation_path)

    train_matrix = xgb.DMatrix(x_train, label=y_train)
    validation_matrix = xgb.DMatrix(x_validation, label=y_validation)

    parameters = {
        "objective": "multi:softprob",
        "num_class": num_class,
        "max_depth": 7,
        "eta": 0.15,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
        "eval_metric": "mlogloss",
    }

    booster = xgb.train(
        params=parameters,
        dtrain=train_matrix,
        num_boost_round=160,
        evals=[(validation_matrix, "validation")],
        verbose_eval=False,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(output_path))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)

    args = parser.parse_args()
    metadata = load_metadata(args.input_dir)

    train_model(
        train_path=args.input_dir / "hero" / "train.csv",
        validation_path=args.input_dir / "hero" / "validation.csv",
        num_class=int(metadata["hero_num_class"]),
        output_path=args.artifact_dir / "hero_model.xgb",
    )
    train_model(
        train_path=args.input_dir / "item" / "train.csv",
        validation_path=args.input_dir / "item" / "validation.csv",
        num_class=int(metadata["item_num_class"]),
        output_path=args.artifact_dir / "item_model.xgb",
    )

    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        args.input_dir / "metadata" / "feature_metadata.json",
        args.artifact_dir / "feature_metadata.json",
    )

    print(f"Local XGBoost artifacts written to {args.artifact_dir}")


if __name__ == "__main__":
    main()
