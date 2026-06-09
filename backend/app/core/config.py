from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "PickYourPick API"
    app_version: str = "0.1.0"
    debug: bool = True

    postgres_database_url: str = (
        "postgresql://pickyourpick_user:"
        "pickyourpick_password@localhost:5432/pickyourpick"
    )

    mongo_database_url: str = "mongodb://localhost:27017"
    mongo_database_name: str = "pickyourpick"

    opendota_base_url: str = "https://api.opendota.com/api"
    opendota_max_full_matches_per_update: int = 20


settings = Settings()