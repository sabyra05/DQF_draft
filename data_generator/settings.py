from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = ROOT_DIR / ".env"

class Settings(BaseSettings):
    INFLUXDB_TOKEN: str
    INFLUXDB_BUCKET: str
    INFLUXDB_ORGANIZATION: str
    INFLUXDB_URL: str

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra = "ignore"
    )

settings = Settings()