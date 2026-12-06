from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SME Ops & Quote Triage Copilot"
    environment: str = "development"
    api_bearer_token: str = "dev-secret-token-change-in-prod"
    database_url: str = "postgresql+asyncpg://ops_user:ops_password@localhost:5433/ops_copilot"
    anthropic_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()