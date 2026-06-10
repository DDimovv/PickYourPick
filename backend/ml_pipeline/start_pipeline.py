import boto3

from app.core.config import settings
from app.ml.model_paths import PIPELINE_NAME


def main() -> None:
    client = boto3.client(
        "sagemaker",
        region_name=settings.aws_region,
    )

    response = client.start_pipeline_execution(
        PipelineName=PIPELINE_NAME,
        PipelineParameters=[
            {
                "Name": "ModelApprovalStatus",
                "Value": "PendingManualApproval",
            }
        ],
    )

    print("Started SageMaker pipeline execution.")
    print(response["PipelineExecutionArn"])


if __name__ == "__main__":
    main()