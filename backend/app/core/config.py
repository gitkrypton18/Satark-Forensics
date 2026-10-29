from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql://sfic:sfic_dev_password@localhost:5433/sfic"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
