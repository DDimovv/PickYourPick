from __future__ import annotations

import boto3
import sagemaker
from sagemaker import image_uris
from sagemaker.estimator import Estimator
from sagemaker.inputs import TrainingInput
from sagemaker.model import Model
from sagemaker.processing import ProcessingInput, ProcessingOutput, ScriptProcessor
from sagemaker.workflow.condition_step import ConditionStep
from sagemaker.workflow.conditions import ConditionGreaterThanOrEqualTo
from sagemaker.workflow.functions import JsonGet
from sagemaker.workflow.model_step import ModelStep
from sagemaker.workflow.parameters import ParameterFloat, ParameterString
from sagemaker.workflow.pipeline import Pipeline
from sagemaker.workflow.pipeline_context import PipelineSession
from sagemaker.workflow.properties import PropertyFile
from sagemaker.workflow.steps import ProcessingStep, TrainingStep

from app.core.config import settings
from app.ml.model_paths import PIPELINE_NAME


def create_model_package_group_if_missing(group_name: str) -> None:
    client = boto3.client("sagemaker", region_name=settings.aws_region)

    try:
        client.describe_model_package_group(
            ModelPackageGroupName=group_name,
        )
        print(f"Model package group exists: {group_name}")
    except client.exceptions.ClientError:
        client.create_model_package_group(
            ModelPackageGroupName=group_name,
            ModelPackageGroupDescription=f"Model package group for {group_name}",
        )
        print(f"Created model package group: {group_name}")


def build_pipeline() -> Pipeline:
    if not settings.sagemaker_bucket:
        raise ValueError("sagemaker_bucket is not configured.")

    if not settings.sagemaker_role_arn:
        raise ValueError("sagemaker_role_arn is not configured.")

    create_model_package_group_if_missing(settings.hero_model_package_group)
    create_model_package_group_if_missing(settings.item_model_package_group)

    boto_session = boto3.Session(region_name=settings.aws_region)
    pipeline_session = PipelineSession(boto_session=boto_session)

    processing_instance_type = ParameterString(
        name="ProcessingInstanceType",
        default_value="ml.m5.large",
    )

    training_instance_type = ParameterString(
        name="TrainingInstanceType",
        default_value="ml.m5.large",
    )

    hero_top3_threshold = ParameterFloat(
        name="HeroTop3Threshold",
        default_value=settings.hero_top_k_threshold,
    )

    item_top5_threshold = ParameterFloat(
        name="ItemTop5Threshold",
        default_value=settings.item_top_k_threshold,
    )

    model_approval_status = ParameterString(
        name="ModelApprovalStatus",
        default_value="PendingManualApproval",
    )

    sklearn_image_uri = image_uris.retrieve(
        framework="sklearn",
        region=settings.aws_region,
        version="1.2-1",
    )

    xgboost_image_uri = image_uris.retrieve(
        framework="xgboost",
        region=settings.aws_region,
        version="1.7-1",
    )

    raw_s3_prefix = f"s3://{settings.sagemaker_bucket}/{settings.sagemaker_prefix}/raw"

    preprocessing_output_s3 = (
        f"s3://{settings.sagemaker_bucket}/"
        f"{settings.sagemaker_prefix}/pipeline/preprocessing"
    )

    processor = ScriptProcessor(
        image_uri=sklearn_image_uri,
        command=["python3"],
        role=settings.sagemaker_role_arn,
        instance_count=1,
        instance_type=processing_instance_type,
        sagemaker_session=pipeline_session,
    )

    evaluation_processor = ScriptProcessor(
        image_uri=xgboost_image_uri,
        command=["python3"],
        role=settings.sagemaker_role_arn,
        instance_count=1,
        instance_type=processing_instance_type,
        sagemaker_session=pipeline_session,
    )

    preprocess_step = ProcessingStep(
        name="PreprocessDotaData",
        processor=processor,
        code="ml_pipeline/src/preprocess.py",
        inputs=[
            ProcessingInput(
                source=f"{raw_s3_prefix}/matches.jsonl",
                destination="/opt/ml/processing/input/matches.jsonl",
            ),
            ProcessingInput(
                source=f"{raw_s3_prefix}/heroes.json",
                destination="/opt/ml/processing/input/heroes.json",
            ),
            ProcessingInput(
                source=f"{raw_s3_prefix}/items.json",
                destination="/opt/ml/processing/input/items.json",
            ),
        ],
        outputs=[
            ProcessingOutput(
                output_name="processed",
                source="/opt/ml/processing/output",
                destination=preprocessing_output_s3,
            )
        ],
    )

    # You must update these after first preprocessing if num_class changes.
    # For project usage, start with safe upper bounds based on Dota classes.
    hero_num_class = "150"
    item_num_class = "400"

    hero_estimator = Estimator(
        image_uri=xgboost_image_uri,
        role=settings.sagemaker_role_arn,
        instance_count=1,
        instance_type=training_instance_type,
        volume_size=10,
        output_path=(
            f"s3://{settings.sagemaker_bucket}/"
            f"{settings.sagemaker_prefix}/pipeline/hero-model-output"
        ),
        sagemaker_session=pipeline_session,
        hyperparameters={
            "objective": "multi:softprob",
            "num_class": hero_num_class,
            "num_round": "160",
            "max_depth": "7",
            "eta": "0.15",
            "subsample": "0.85",
            "colsample_bytree": "0.85",
            "eval_metric": "mlogloss",
        },
    )

    hero_training_step = TrainingStep(
        name="TrainHeroXGBoost",
        estimator=hero_estimator,
        inputs={
            "train": TrainingInput(
                s3_data=preprocess_step.properties.ProcessingOutputConfig.Outputs[
                    "processed"
                ].S3Output.S3Uri + "/hero_train.csv",
                content_type="text/csv",
            ),
            "validation": TrainingInput(
                s3_data=preprocess_step.properties.ProcessingOutputConfig.Outputs[
                    "processed"
                ].S3Output.S3Uri + "/hero_validation.csv",
                content_type="text/csv",
            ),
        },
    )

    item_estimator = Estimator(
        image_uri=xgboost_image_uri,
        role=settings.sagemaker_role_arn,
        instance_count=1,
        instance_type=training_instance_type,
        volume_size=10,
        output_path=(
            f"s3://{settings.sagemaker_bucket}/"
            f"{settings.sagemaker_prefix}/pipeline/item-model-output"
        ),
        sagemaker_session=pipeline_session,
        hyperparameters={
            "objective": "multi:softprob",
            "num_class": item_num_class,
            "num_round": "160",
            "max_depth": "7",
            "eta": "0.15",
            "subsample": "0.85",
            "colsample_bytree": "0.85",
            "eval_metric": "mlogloss",
        },
    )

    item_training_step = TrainingStep(
        name="TrainItemXGBoost",
        estimator=item_estimator,
        inputs={
            "train": TrainingInput(
                s3_data=preprocess_step.properties.ProcessingOutputConfig.Outputs[
                    "processed"
                ].S3Output.S3Uri + "/item_train.csv",
                content_type="text/csv",
            ),
            "validation": TrainingInput(
                s3_data=preprocess_step.properties.ProcessingOutputConfig.Outputs[
                    "processed"
                ].S3Output.S3Uri + "/item_validation.csv",
                content_type="text/csv",
            ),
        },
    )

    hero_evaluation_report = PropertyFile(
        name="HeroEvaluationReport",
        output_name="evaluation",
        path="hero_evaluation.json",
    )

    hero_evaluation_step = ProcessingStep(
        name="EvaluateHeroModel",
        processor=evaluation_processor,
        code="ml_pipeline/src/evaluate.py",
        inputs=[
            ProcessingInput(
                source=hero_training_step.properties.ModelArtifacts.S3ModelArtifacts,
                destination="/opt/ml/processing/model/model.tar.gz",
            ),
            ProcessingInput(
                source=preprocess_step.properties.ProcessingOutputConfig.Outputs[
                    "processed"
                ].S3Output.S3Uri + "/hero_validation.csv",
                destination="/opt/ml/processing/validation/validation.csv",
            ),
        ],
        outputs=[
            ProcessingOutput(
                output_name="evaluation",
                source="/opt/ml/processing/evaluation",
                destination=(
                    f"s3://{settings.sagemaker_bucket}/"
                    f"{settings.sagemaker_prefix}/pipeline/hero-evaluation"
                ),
            )
        ],
        job_arguments=[
            "--model-tar",
            "/opt/ml/processing/model/model.tar.gz",
            "--validation-csv",
            "/opt/ml/processing/validation/validation.csv",
            "--output-json",
            "/opt/ml/processing/evaluation/hero_evaluation.json",
            "--top-k",
            "3",
        ],
        property_files=[hero_evaluation_report],
    )

    item_evaluation_report = PropertyFile(
        name="ItemEvaluationReport",
        output_name="evaluation",
        path="item_evaluation.json",
    )

    item_evaluation_step = ProcessingStep(
        name="EvaluateItemModel",
        processor=evaluation_processor,
        code="ml_pipeline/src/evaluate.py",
        inputs=[
            ProcessingInput(
                source=item_training_step.properties.ModelArtifacts.S3ModelArtifacts,
                destination="/opt/ml/processing/model/model.tar.gz",
            ),
            ProcessingInput(
                source=preprocess_step.properties.ProcessingOutputConfig.Outputs[
                    "processed"
                ].S3Output.S3Uri + "/item_validation.csv",
                destination="/opt/ml/processing/validation/validation.csv",
            ),
        ],
        outputs=[
            ProcessingOutput(
                output_name="evaluation",
                source="/opt/ml/processing/evaluation",
                destination=(
                    f"s3://{settings.sagemaker_bucket}/"
                    f"{settings.sagemaker_prefix}/pipeline/item-evaluation"
                ),
            )
        ],
        job_arguments=[
            "--model-tar",
            "/opt/ml/processing/model/model.tar.gz",
            "--validation-csv",
            "/opt/ml/processing/validation/validation.csv",
            "--output-json",
            "/opt/ml/processing/evaluation/item_evaluation.json",
            "--top-k",
            "5",
        ],
        property_files=[item_evaluation_report],
    )

    hero_model = Model(
        image_uri=xgboost_image_uri,
        model_data=hero_training_step.properties.ModelArtifacts.S3ModelArtifacts,
        role=settings.sagemaker_role_arn,
        sagemaker_session=pipeline_session,
    )

    hero_register_step = ModelStep(
        name="RegisterHeroModel",
        step_args=hero_model.register(
            content_types=["text/csv"],
            response_types=["text/csv"],
            inference_instances=["ml.m5.large"],
            transform_instances=["ml.m5.large"],
            model_package_group_name=settings.hero_model_package_group,
            approval_status=model_approval_status,
        ),
    )

    item_model = Model(
        image_uri=xgboost_image_uri,
        model_data=item_training_step.properties.ModelArtifacts.S3ModelArtifacts,
        role=settings.sagemaker_role_arn,
        sagemaker_session=pipeline_session,
    )

    item_register_step = ModelStep(
        name="RegisterItemModel",
        step_args=item_model.register(
            content_types=["text/csv"],
            response_types=["text/csv"],
            inference_instances=["ml.m5.large"],
            transform_instances=["ml.m5.large"],
            model_package_group_name=settings.item_model_package_group,
            approval_status=model_approval_status,
        ),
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

    pipeline = Pipeline(
        name=PIPELINE_NAME,
        parameters=[
            processing_instance_type,
            training_instance_type,
            model_approval_status,
            hero_top3_threshold,
            item_top5_threshold,
        ],
        steps=[
            preprocess_step,
            hero_training_step,
            item_training_step,
            hero_evaluation_step,
            item_evaluation_step,
            hero_condition_step,
            item_condition_step,
        ],
        sagemaker_session=pipeline_session,
    )

    return pipeline


def main() -> None:
    pipeline = build_pipeline()

    pipeline.upsert(role_arn=settings.sagemaker_role_arn)

    print(f"Created/updated SageMaker pipeline: {PIPELINE_NAME}")


if __name__ == "__main__":
    main()
