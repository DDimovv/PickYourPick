from __future__ import annotations

from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings


def get_latest_approved_model_package_arn(package_group_name: str) -> str:
    client = boto3.client("sagemaker", region_name=settings.aws_region)

    response = client.list_model_packages(
        ModelPackageGroupName=package_group_name,
        ModelApprovalStatus="Approved",
        SortBy="CreationTime",
        SortOrder="Descending",
        MaxResults=1,
    )

    summaries = response.get("ModelPackageSummaryList", [])

    if not summaries:
        raise ValueError(f"No approved model package found for {package_group_name}")

    return summaries[0]["ModelPackageArn"]


def endpoint_exists(client, endpoint_name: str) -> bool:
    try:
        client.describe_endpoint(EndpointName=endpoint_name)
        return True
    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")
        if error_code == "ValidationException":
            return False
        raise


def deploy_model_package(
    package_group_name: str,
    endpoint_name: str,
    instance_type: str = "ml.m5.large",
) -> None:
    if not settings.sagemaker_role_arn:
        raise ValueError("SAGEMAKER_ROLE_ARN is required to create SageMaker models.")

    client = boto3.client("sagemaker", region_name=settings.aws_region)
    model_package_arn = get_latest_approved_model_package_arn(package_group_name)
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    model_name = f"{endpoint_name}-model-{suffix}"
    endpoint_config_name = f"{endpoint_name}-config-{suffix}"

    client.create_model(
        ModelName=model_name,
        ExecutionRoleArn=settings.sagemaker_role_arn,
        PrimaryContainer={
            "ModelPackageName": model_package_arn,
        },
    )

    client.create_endpoint_config(
        EndpointConfigName=endpoint_config_name,
        ProductionVariants=[
            {
                "VariantName": "AllTraffic",
                "ModelName": model_name,
                "InitialInstanceCount": 1,
                "InstanceType": instance_type,
            }
        ],
        DataCaptureConfig={
            "EnableCapture": True,
            "InitialSamplingPercentage": 100,
            "DestinationS3Uri": (
                f"s3://{settings.sagemaker_bucket}/"
                f"{settings.sagemaker_prefix}/endpoint-data-capture/{endpoint_name}"
            ),
            "CaptureOptions": [
                {"CaptureMode": "Input"},
                {"CaptureMode": "Output"},
            ],
        },
    )

    if endpoint_exists(client, endpoint_name):
        print(f"Updating endpoint: {endpoint_name}")
        client.update_endpoint(
            EndpointName=endpoint_name,
            EndpointConfigName=endpoint_config_name,
        )
    else:
        print(f"Creating endpoint: {endpoint_name}")
        client.create_endpoint(
            EndpointName=endpoint_name,
            EndpointConfigName=endpoint_config_name,
        )

    waiter = client.get_waiter("endpoint_in_service")
    waiter.wait(
        EndpointName=endpoint_name,
        WaiterConfig={
            "Delay": 30,
            "MaxAttempts": 80,
        },
    )

    description = client.describe_endpoint(EndpointName=endpoint_name)
    print(f"Endpoint {endpoint_name} status: {description['EndpointStatus']}")
    print(f"Model package: {model_package_arn}")


def main() -> None:
    deploy_model_package(
        package_group_name=settings.hero_model_package_group,
        endpoint_name=settings.hero_endpoint_name,
    )
    deploy_model_package(
        package_group_name=settings.item_model_package_group,
        endpoint_name=settings.item_endpoint_name,
    )


if __name__ == "__main__":
    main()
