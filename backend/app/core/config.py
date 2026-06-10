from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    app_name: str = "PickYourPick API"
    app_version: str = "0.1.0"
    debug: bool = True

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "pickyourpick"
    postgres_user: str = "pickyourpick_user"
    postgres_password: str = "pickyourpick_password"

    mongo_host: str = "localhost"
    mongo_port: int = 27017
    mongo_database_name: str = "pickyourpick"
    mongo_username: str = ""
    mongo_password: str = ""
    mongo_auth_source: str = "admin"

    opendota_base_url: str = "https://api.opendota.com/api"
    opendota_max_full_matches_per_update: int = 20

    aws_region: str = "eu-central-1"
    sagemaker_role_arn: str = ""
    sagemaker_bucket: str = ""
    sagemaker_prefix: str = "pickyourpick"

    hero_endpoint_name: str = "pickyourpick-hero-xgboost-endpoint"
    item_endpoint_name: str = "pickyourpick-item-xgboost-endpoint"

    hero_model_package_group: str = "pickyourpick-hero-xgboost-group"
    item_model_package_group: str = "pickyourpick-item-xgboost-group"

    hero_top_k_threshold: float = 0.20
    item_top_k_threshold: float = 0.15
    enable_local_recommender_fallback: bool = True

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


settings = Settings()