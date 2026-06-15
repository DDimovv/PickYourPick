from __future__ import annotations

import argparse
import json
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb


def extract_model(model_tar_path: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    with tarfile.open(model_tar_path, "r:gz") as tar:
        tar.extractall(path=output_dir)

    possible_paths = [
        output_dir / "xgboost-model",
        output_dir / "model.xgb",
    ]

    for path in possible_paths:
        if path.exists():
            return path

    files = list(output_dir.iterdir())

    if not files:
        raise FileNotFoundError("No model file found in model.tar.gz")

    return files[0]


def evaluate_model(
    model_tar_path: Path,
    validation_csv_path: Path,
    output_path: Path,
    top_k: int,
) -> None:
    model_path = extract_model(
        model_tar_path=model_tar_path,
        output_dir=output_path.parent / "extracted_model",
    )

    df = pd.read_csv(validation_csv_path, header=None)

    y_true = df.iloc[:, 0].astype(int).to_numpy()
    x_values = df.iloc[:, 1:].to_numpy()

    booster = xgb.Booster()
    booster.load_model(str(model_path))

    dmatrix = xgb.DMatrix(x_values)

    probabilities = booster.predict(dmatrix)

    if probabilities.ndim == 1:
        y_pred = (probabilities > 0.5).astype(int)
    else:
        y_pred = np.argmax(probabilities, axis=1)

    accuracy = float(np.mean(y_true == y_pred))

    metrics = {
        "accuracy": accuracy,
    }

    if probabilities.ndim > 1:
        usable_top_k = min(top_k, probabilities.shape[1])
        top_k_predictions = np.argsort(probabilities, axis=1)[:, -usable_top_k:]
        top_k_matches = [
            true_label in predicted_labels
            for true_label, predicted_labels in zip(y_true, top_k_predictions)
        ]

        top_k_accuracy = float(np.mean(top_k_matches))
        metrics[f"top_{usable_top_k}_accuracy"] = top_k_accuracy
        metrics[f"top_{top_k}_accuracy"] = top_k_accuracy

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(metrics, file, indent=2)

    print("Evaluation metrics:")
    print(metrics)


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument("--model-tar", type=str, required=True)
    parser.add_argument("--validation-csv", type=str, required=True)
    parser.add_argument("--output-json", type=str, required=True)
    parser.add_argument("--top-k", type=int, required=True)

    args = parser.parse_args()

    evaluate_model(
        model_tar_path=Path(args.model_tar),
        validation_csv_path=Path(args.validation_csv),
        output_path=Path(args.output_json),
        top_k=args.top_k,
    )


if __name__ == "__main__":
    main()
