from urllib.parse import quote_plus

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def env_field(default: object, *env_names: str):
    return Field(default, validation_alias=AliasChoices(*env_names))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = env_field("PickYourPick API", "APP_NAME", "PICKYOURPICK_APP_NAME")
    app_version: str = env_field("0.1.0", "APP_VERSION", "PICKYOURPICK_APP_VERSION")
    debug: bool = env_field(True, "DEBUG", "PICKYOURPICK_DEBUG")

    postgres_host: str = env_field("localhost", "POSTGRES_HOST", "PICKYOURPICK_POSTGRES_HOST")
    postgres_port: int = env_field(5432, "POSTGRES_PORT", "PICKYOURPICK_POSTGRES_PORT")
    postgres_db: str = env_field("pickyourpick", "POSTGRES_DB", "PICKYOURPICK_POSTGRES_DB")
    postgres_user: str = env_field(
        "pickyourpick_user",
        "POSTGRES_USER",
        "PICKYOURPICK_POSTGRES_USER",
    )
    postgres_password: str = env_field(
        "pickyourpick_password",
        "POSTGRES_PASSWORD",
        "PICKYOURPICK_POSTGRES_PASSWORD",
    )

    mongo_host: str = env_field("localhost", "MONGO_HOST", "PICKYOURPICK_MONGO_HOST")
    mongo_port: int = env_field(27017, "MONGO_PORT", "PICKYOURPICK_MONGO_PORT")
    mongo_database_name: str = env_field(
        "pickyourpick",
        "MONGO_DATABASE_NAME",
        "PICKYOURPICK_MONGO_DATABASE_NAME",
    )
    mongo_username: str = env_field("", "MONGO_USERNAME", "PICKYOURPICK_MONGO_USERNAME")
    mongo_password: str = env_field("", "MONGO_PASSWORD", "PICKYOURPICK_MONGO_PASSWORD")
    mongo_auth_source: str = env_field("admin", "MONGO_AUTH_SOURCE", "PICKYOURPICK_MONGO_AUTH_SOURCE")
    mongo_uri: str = env_field("", "MONGO_URI", "PICKYOURPICK_MONGO_URI")

    opendota_base_url: str = env_field(
        "https://api.opendota.com/api",
        "OPENDOTA_BASE_URL",
        "PICKYOURPICK_OPENDOTA_BASE_URL",
    )
    opendota_max_full_matches_per_update: int = env_field(
        20,
        "OPENDOTA_MAX_FULL_MATCHES_PER_UPDATE",
        "PICKYOURPICK_OPENDOTA_MAX_FULL_MATCHES_PER_UPDATE",
    )

    aws_region: str = env_field("eu-central-1", "AWS_REGION", "AWS_DEFAULT_REGION", "PICKYOURPICK_AWS_REGION")
    sagemaker_role_arn: str = env_field("", "SAGEMAKER_ROLE_ARN", "PICKYOURPICK_SAGEMAKER_ROLE_ARN")
    sagemaker_bucket: str = env_field("", "SAGEMAKER_BUCKET", "S3_BUCKET", "PICKYOURPICK_SAGEMAKER_BUCKET")
    sagemaker_prefix: str = env_field("pickyourpick", "SAGEMAKER_PREFIX", "PICKYOURPICK_SAGEMAKER_PREFIX")

    hero_endpoint_name: str = env_field(
        "pickyourpick-hero-xgboost-endpoint",
        "HERO_ENDPOINT_NAME",
        "PICKYOURPICK_HERO_ENDPOINT_NAME",
    )
    item_endpoint_name: str = env_field(
        "pickyourpick-item-xgboost-endpoint",
        "ITEM_ENDPOINT_NAME",
        "PICKYOURPICK_ITEM_ENDPOINT_NAME",
    )

    hero_model_package_group: str = env_field(
        "pickyourpick-hero-xgboost-group",
        "HERO_MODEL_PACKAGE_GROUP",
        "PICKYOURPICK_HERO_MODEL_PACKAGE_GROUP",
    )
    item_model_package_group: str = env_field(
        "pickyourpick-item-xgboost-group",
        "ITEM_MODEL_PACKAGE_GROUP",
        "PICKYOURPICK_ITEM_MODEL_PACKAGE_GROUP",
    )

    hero_top_k_threshold: float = env_field(0.20, "HERO_TOP_K_THRESHOLD", "PICKYOURPICK_HERO_TOP_K_THRESHOLD")
    item_top_k_threshold: float = env_field(0.15, "ITEM_TOP_K_THRESHOLD", "PICKYOURPICK_ITEM_TOP_K_THRESHOLD")
    enable_local_recommender_fallback: bool = env_field(
        True,
        "ENABLE_LOCAL_RECOMMENDER_FALLBACK",
        "PICKYOURPICK_ENABLE_LOCAL_RECOMMENDER_FALLBACK",
    )

    @field_validator("debug", "enable_local_recommender_fallback", mode="before")
    @classmethod
    def parse_bool_setting(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip().lower()

            if normalized in {"1", "true", "yes", "on", "debug", "development"}:
                return True

            if normalized in {"0", "false", "no", "off", "release", "production"}:
                return False

        return value

    @property
    def postgres_database_url(self) -> str:
        postgres_user = quote_plus(self.postgres_user)
        postgres_password = quote_plus(self.postgres_password)

        return (
            f"postgresql://{postgres_user}:"
            f"{postgres_password}@"
            f"{self.postgres_host}:{self.postgres_port}/"
            f"{self.postgres_db}"
        )

    @property
    def mongo_database_url(self) -> str:
        if self.mongo_uri:
            return self.mongo_uri

        if not self.mongo_username or not self.mongo_password:
            return f"mongodb://{self.mongo_host}:{self.mongo_port}"

        mongo_username = quote_plus(self.mongo_username)
        mongo_password = quote_plus(self.mongo_password)

        return (
            f"mongodb://{mongo_username}:{mongo_password}@"
            f"{self.mongo_host}:{self.mongo_port}/"
            f"{self.mongo_database_name}"
            f"?authSource={self.mongo_auth_source}"
        )

    data_source: str = "local"
    data_dir: str = "data"
    s3_bucket: str = ""
    s3_kaggle_prefix: str = ""
    s3_download_dir: str = "/tmp/pickyourpick-data"

settings = Settings()
