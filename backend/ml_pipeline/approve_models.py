import boto3

from app.core.config import settings


def approve_latest_model_package(package_group_name: str) -> None:
    client = boto3.client(
        "sagemaker",
        region_name=settings.aws_region,
    )

    response = client.list_model_packages(
        ModelPackageGroupName=package_group_name,
        SortBy="CreationTime",
        SortOrder="Descending",
        MaxResults=1,
    )

    summaries = response.get("ModelPackageSummaryList", [])

    if not summaries:
        raise ValueError(f"No model packages found for {package_group_name}")

    model_package_arn = summaries[0]["ModelPackageArn"]
    current_status = summaries[0].get("ModelApprovalStatus", "Unknown")

    client.update_model_package(
        ModelPackageArn=model_package_arn,
        ModelApprovalStatus="Approved",
    )

    print(f"Approved latest model package: {model_package_arn}")
    print(f"Previous approval status: {current_status}")


def main() -> None:
    approve_latest_model_package(settings.hero_model_package_group)
    approve_latest_model_package(settings.item_model_package_group)


if __name__ == "__main__":
    main()
