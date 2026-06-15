from __future__ import annotations

import boto3

from app.core.config import settings
from app.core.exceptions import ModelUnavailableError


class SageMakerPredictor:
    def __init__(self) -> None:
        self.runtime_client = boto3.client(
            "sagemaker-runtime",
            region_name=settings.aws_region,
        )

    def predict_probabilities(
        self,
        endpoint_name: str,
        feature_row: list[float],
    ) -> list[float]:
        payload = ",".join(str(value) for value in feature_row)

        response = self.runtime_client.invoke_endpoint(
            EndpointName=endpoint_name,
            ContentType="text/csv",
            Body=payload,
        )

        body = response["Body"].read().decode("utf-8").strip()

        if not body:
            raise ModelUnavailableError(
                f"Empty response from SageMaker endpoint {endpoint_name}"
            )

        return [float(value) for value in body.split(",")]


sagemaker_predictor = SageMakerPredictor()
