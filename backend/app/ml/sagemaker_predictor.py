from __future__ import annotations

import boto3
from botocore.client import BaseClient

from app.core.config import settings
from app.core.exceptions import ModelUnavailableError


class SageMakerPredictor:
    def __init__(self) -> None:
        self._runtime_client: BaseClient | None = None

    @property
    def runtime_client(self) -> BaseClient:
        if self._runtime_client is None:
            self._runtime_client = boto3.client(
                "sagemaker-runtime",
                region_name=settings.aws_region,
            )

        return self._runtime_client

    def predict_probabilities(
        self,
        endpoint_name: str,
        feature_row: list[float],
    ) -> list[float]:
        payload = ",".join(str(value) for value in feature_row)

        response = self.runtime_client.invoke_endpoint(
            EndpointName=endpoint_name,
            ContentType="text/csv",
            Body=payload.encode("utf-8"),
        )

        body = response["Body"].read().decode("utf-8").strip()

        if not body:
            raise ModelUnavailableError(
                f"Empty response from SageMaker endpoint {endpoint_name}"
            )

        values = body.replace("\n", ",").split(",")

        return [
            float(value)
            for value in values
            if value.strip()
        ]


sagemaker_predictor = SageMakerPredictor()
