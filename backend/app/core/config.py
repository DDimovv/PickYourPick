from urllib.parse import quote_plus

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str
    app_version: str
    debug: bool

    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: str
    postgres_sslmode: str = ""

    mongo_host: str
    mongo_port: int
    mongo_database_name: str
    mongo_username: str
    mongo_password: str
    mongo_auth_source: str
    mongo_uri: str

    opendota_base_url: str
    opendota_max_full_matches_per_update: int

    aws_region: str

    hero_top_k_threshold: float
    item_top_k_threshold: float
    local_ml_artifact_dir: str
    feature_metadata_cache_path: str
    enable_local_recommender_fallback: bool

    data_source: str
    data_dir: str
    s3_bucket: str
    s3_kaggle_prefix: str
    s3_download_dir: str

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

        database_url = (
            f"postgresql://{postgres_user}:"
            f"{postgres_password}@"
            f"{self.postgres_host}:{self.postgres_port}/"
            f"{self.postgres_db}"
        )

        if self.postgres_sslmode:
            database_url = f"{database_url}?sslmode={quote_plus(self.postgres_sslmode)}"

        return database_url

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


settings = Settings()
