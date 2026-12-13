from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "AI Powered Analytics Assistant"
    secret_key: str = ""
    database_url: str = "sqlite:///./analytics.db"
    upload_dir: str = "./uploads"
    max_upload_mb: int = 25
    access_token_expire_minutes: int = 60
    admin_key: str = ""
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        # Hosts such as Neon give postgresql:// URLs; SQLAlchemy needs the driver name.
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
