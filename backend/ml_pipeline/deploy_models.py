import boto3
import sagemaker
from sagemaker.model import ModelPackage
from sagemaker.model_monitor import DataCaptureConfig

from app.core.config import settings


def get_latest_approved_model_package_arn(package_group_name: str) -> str:
    client = boto3.client(
        "sagemaker",
        region_name=settings.aws_region,
    )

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


def deploy_model_package(
    package_group_name: str,
    endpoint_name: str,
) -> None:
    session = sagemaker.Session(
        boto_session=boto3.Session(region_name=settings.aws_region)
    )

    model_package_arn = get_latest_approved_model_package_arn(package_group_name)

    model_package = ModelPackage(
        role=settings.sagemaker_role_arn,
        model_package_arn=model_package_arn,
        sagemaker_session=session,
    )

    data_capture_config = DataCaptureConfig(
        enable_capture=True,
        sampling_percentage=100,
        destination_s3_uri=(
            f"s3://{settings.sagemaker_bucket}/"
            f"{settings.sagemaker_prefix}/endpoint-data-capture/{endpoint_name}"
        ),
        capture_options=["REQUEST", "RESPONSE"],
    )

    model_package.deploy(
        initial_instance_count=1,
        instance_type="ml.m5.large",
        endpoint_name=endpoint_name,
        data_capture_config=data_capture_config,
    )

    print(f"Deployed endpoint: {endpoint_name}")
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