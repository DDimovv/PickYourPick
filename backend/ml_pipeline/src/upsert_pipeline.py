from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings
from app.ml.model_paths import PIPELINE_NAME


PROCESSED_PREFIX = "processed"


def processed_s3_uri(*parts: str) -> str:
    key = "/".join([PROCESSED_PREFIX, *parts])
    return f"s3://{settings.sagemaker_bucket}/{key}"


def load_processed_metadata(file_name: str) -> dict:
    if not settings.sagemaker_bucket:
        raise ValueError("SAGEMAKER_BUCKET is not configured.")

    key = f"{PROCESSED_PREFIX}/metadata/{file_name}"
    client = boto3.client("s3", region_name=settings.aws_region)

    try:
        response = client.get_object(
            Bucket=settings.sagemaker_bucket,
            Key=key,
        )
    except ClientError as error:
        raise ValueError(
            f"Missing processed metadata at s3://{settings.sagemaker_bucket}/{key}. "
            "Run python -m ml_pipeline.src.preprocess first."
        ) from error

    return json.loads(response["Body"].read().decode("utf-8"))


def create_model_package_group_if_missing(group_name: str) -> None:
    client = boto3.client("sagemaker", region_name=settings.aws_region)

    try:
        client.describe_model_package_group(ModelPackageGroupName=group_name)
        print(f"Model package group exists: {group_name}")
    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")
        if error_code not in {"ValidationException", "ResourceNotFound"}:
            raise

        client.create_model_package_group(
            ModelPackageGroupName=group_name,
            ModelPackageGroupDescription=f"Model package group for {group_name}",
        )
        print(f"Created model package group: {group_name}")


def build_training_step(
    name: str,
    output_subdir: str,
    num_class: int,
    training_instance_type: Any,
    pipeline_session: Any,
    xgboost_image_uri: str,
    train_s3_uri: str,
    validation_s3_uri: str,
) -> Any:
    from sagemaker.estimator import Estimator
    from sagemaker.inputs import TrainingInput
    from sagemaker.workflow.steps import TrainingStep

    estimator = Estimator(
        image_uri=xgboost_image_uri,
        role=settings.sagemaker_role_arn,
        instance_count=1,
        instance_type=training_instance_type,
        volume_size=10,
        output_path=(
            f"s3://{settings.sagemaker_bucket}/"
            f"{settings.sagemaker_prefix}/model-artifacts/{output_subdir}"
        ),
        sagemaker_session=pipeline_session,
        hyperparameters={
            "objective": "multi:softprob",
            "num_class": str(num_class),
            "num_round": "160",
            "max_depth": "7",
            "eta": "0.15",
            "subsample": "0.85",
            "colsample_bytree": "0.85",
            "eval_metric": "mlogloss",
        },
    )

    return TrainingStep(
        name=name,
        estimator=estimator,
        inputs={
            "train": TrainingInput(
                s3_data=train_s3_uri,
                content_type="text/csv",
            ),
            "validation": TrainingInput(
                s3_data=validation_s3_uri,
                content_type="text/csv",
            ),
        },
    )


def build_evaluation_step(
    name: str,
    report_name: str,
    report_path: str,
    model_artifact_s3_uri,
    test_s3_uri: str,
    output_subdir: str,
    top_k: int,
    evaluation_processor: Any,
) -> tuple[Any, Any]:
    from sagemaker.processing import ProcessingInput, ProcessingOutput
    from sagemaker.workflow.properties import PropertyFile
    from sagemaker.workflow.steps import ProcessingStep

    property_file = PropertyFile(
        name=report_name,
        output_name="evaluation",
        path=report_path,
    )

    step = ProcessingStep(
        name=name,
        processor=evaluation_processor,
        code="ml_pipeline/src/evaluate.py",
        inputs=[
            ProcessingInput(
                source=model_artifact_s3_uri,
                destination="/opt/ml/processing/model",
            ),
            ProcessingInput(
                source=test_s3_uri,
                destination="/opt/ml/processing/validation/test.csv",
            ),
        ],
        outputs=[
            ProcessingOutput(
                output_name="evaluation",
                source="/opt/ml/processing/evaluation",
                destination=(
                    f"s3://{settings.sagemaker_bucket}/"
                    f"{settings.sagemaker_prefix}/evaluation/{output_subdir}"
                ),
            )
        ],
        job_arguments=[
            "--model-tar",
            "/opt/ml/processing/model/model.tar.gz",
            "--validation-csv",
            "/opt/ml/processing/validation/test.csv",
            "--output-json",
            f"/opt/ml/processing/evaluation/{report_path}",
            "--top-k",
            str(top_k),
        ],
        property_files=[property_file],
    )

    return step, property_file


def build_register_step(
    name: str,
    model_artifact_s3_uri,
    package_group_name: str,
    model_approval_status: Any,
    pipeline_session: Any,
    xgboost_image_uri: str,
) -> Any:
    from sagemaker.model import Model
    from sagemaker.workflow.model_step import ModelStep

    model = Model(
        image_uri=xgboost_image_uri,
        model_data=model_artifact_s3_uri,
        role=settings.sagemaker_role_arn,
        sagemaker_session=pipeline_session,
    )

    return ModelStep(
        name=name,
        step_args=model.register(
            content_types=["text/csv"],
            response_types=["text/csv"],
            inference_instances=["ml.m5.large"],
            transform_instances=["ml.m5.large"],
            model_package_group_name=package_group_name,
            approval_status=model_approval_status,
        ),
    )


def build_pipeline() -> Any:
    try:
        try:
            from sagemaker import image_uris

            retrieve_image_uri = image_uris.retrieve
        except ImportError:
            from sagemaker.image_uris import retrieve as retrieve_image_uri

        from sagemaker.processing import ScriptProcessor
        from sagemaker.workflow.condition_step import ConditionStep
        from sagemaker.workflow.conditions import ConditionGreaterThanOrEqualTo
        from sagemaker.workflow.functions import JsonGet
        from sagemaker.workflow.parameters import ParameterFloat, ParameterString
        from sagemaker.workflow.pipeline import Pipeline
        from sagemaker.workflow.pipeline_context import PipelineSession
    except ImportError as error:
        raise RuntimeError(
            "The SageMaker SDK is required for pipeline operations. "
            "Install backend/requirements-ml.txt before running this command."
        ) from error

    if not settings.sagemaker_bucket:
        raise ValueError("SAGEMAKER_BUCKET is not configured.")

    if not settings.sagemaker_role_arn:
        raise ValueError("SAGEMAKER_ROLE_ARN is not configured.")

    hero_metadata = load_processed_metadata("hero_feature_metadata.json")
    item_metadata = load_processed_metadata("item_feature_metadata.json")

    hero_num_class = int(hero_metadata["num_class"])
    item_num_class = int(item_metadata["num_class"])

    create_model_package_group_if_missing(settings.hero_model_package_group)
    create_model_package_group_if_missing(settings.item_model_package_group)

    boto_session = boto3.Session(region_name=settings.aws_region)
    pipeline_session = PipelineSession(boto_session=boto_session)

    training_instance_type = ParameterString(
        name="TrainingInstanceType",
        default_value="ml.m5.large",
    )
    evaluation_instance_type = ParameterString(
        name="EvaluationInstanceType",
        default_value="ml.m5.large",
    )
    model_approval_status = ParameterString(
        name="ModelApprovalStatus",
        default_value="PendingManualApproval",
    )
    hero_top3_threshold = ParameterFloat(
        name="HeroTop3Threshold",
        default_value=settings.hero_top_k_threshold,
    )
    item_top5_threshold = ParameterFloat(
        name="ItemTop5Threshold",
        default_value=settings.item_top_k_threshold,
    )

    xgboost_image_uri = retrieve_image_uri(
        framework="xgboost",
        region=settings.aws_region,
        version="1.7-1",
    )

    evaluation_processor = ScriptProcessor(
        image_uri=xgboost_image_uri,
        command=["python3"],
        role=settings.sagemaker_role_arn,
        instance_count=1,
        instance_type=evaluation_instance_type,
        sagemaker_session=pipeline_session,
    )

    hero_training_step = build_training_step(
        name="TrainHeroXGBoost",
        output_subdir="hero",
        num_class=hero_num_class,
        training_instance_type=training_instance_type,
        pipeline_session=pipeline_session,
        xgboost_image_uri=xgboost_image_uri,
        train_s3_uri=processed_s3_uri("hero", "train.csv"),
        validation_s3_uri=processed_s3_uri("hero", "validation.csv"),
    )
    item_training_step = build_training_step(
        name="TrainItemXGBoost",
        output_subdir="item",
        num_class=item_num_class,
        training_instance_type=training_instance_type,
        pipeline_session=pipeline_session,
        xgboost_image_uri=xgboost_image_uri,
        train_s3_uri=processed_s3_uri("item", "train.csv"),
        validation_s3_uri=processed_s3_uri("item", "validation.csv"),
    )

    hero_evaluation_step, hero_evaluation_report = build_evaluation_step(
        name="EvaluateHeroModel",
        report_name="HeroEvaluationReport",
        report_path="hero_evaluation.json",
        model_artifact_s3_uri=hero_training_step.properties.ModelArtifacts.S3ModelArtifacts,
        test_s3_uri=processed_s3_uri("hero", "test.csv"),
        output_subdir="hero",
        top_k=3,
        evaluation_processor=evaluation_processor,
    )
    item_evaluation_step, item_evaluation_report = build_evaluation_step(
        name="EvaluateItemModel",
        report_name="ItemEvaluationReport",
        report_path="item_evaluation.json",
        model_artifact_s3_uri=item_training_step.properties.ModelArtifacts.S3ModelArtifacts,
        test_s3_uri=processed_s3_uri("item", "test.csv"),
        output_subdir="item",
        top_k=5,
        evaluation_processor=evaluation_processor,
    )

    hero_register_step = build_register_step(
        name="RegisterHeroModel",
        model_artifact_s3_uri=hero_training_step.properties.ModelArtifacts.S3ModelArtifacts,
        package_group_name=settings.hero_model_package_group,
        model_approval_status=model_approval_status,
        pipeline_session=pipeline_session,
        xgboost_image_uri=xgboost_image_uri,
    )
    item_register_step = build_register_step(
        name="RegisterItemModel",
        model_artifact_s3_uri=item_training_step.properties.ModelArtifacts.S3ModelArtifacts,
        package_group_name=settings.item_model_package_group,
        model_approval_status=model_approval_status,
        pipeline_session=pipeline_session,
        xgboost_image_uri=xgboost_image_uri,
    )

    hero_condition_step = ConditionStep(
        name="CheckHeroModelQuality",
        conditions=[
            ConditionGreaterThanOrEqualTo(
                left=JsonGet(
                    step_name=hero_evaluation_step.name,
                    property_file=hero_evaluation_report,
                    json_path="top_3_accuracy",
                ),
                right=hero_top3_threshold,
            )
        ],
        if_steps=[hero_register_step],
        else_steps=[],
    )
    item_condition_step = ConditionStep(
        name="CheckItemModelQuality",
        conditions=[
            ConditionGreaterThanOrEqualTo(
                left=JsonGet(
                    step_name=item_evaluation_step.name,
                    property_file=item_evaluation_report,
                    json_path="top_5_accuracy",
                ),
                right=item_top5_threshold,
            )
        ],
        if_steps=[item_register_step],
        else_steps=[],
    )

    return Pipeline(
        name=PIPELINE_NAME,
        parameters=[
            training_instance_type,
            evaluation_instance_type,
            model_approval_status,
            hero_top3_threshold,
            item_top5_threshold,
        ],
        steps=[
            hero_training_step,
            item_training_step,
            hero_evaluation_step,
            item_evaluation_step,
            hero_condition_step,
            item_condition_step,
        ],
        sagemaker_session=pipeline_session,
    )


def main() -> None:
    pipeline = build_pipeline()
    pipeline.upsert(role_arn=settings.sagemaker_role_arn)
    print(f"Created/updated SageMaker pipeline: {PIPELINE_NAME}")
    print(f"Hero classes: {load_processed_metadata('hero_feature_metadata.json')['num_class']}")
    print(f"Item classes: {load_processed_metadata('item_feature_metadata.json')['num_class']}")


if __name__ == "__main__":
    main()
