from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    secret_key: str  # required: the app will not start without it
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "dristiroad"
    cors_origins: str = "http://localhost:5173"
    access_token_minutes: int = 480
    upload_dir: str = "uploads"
    max_id_bytes: int = 5 * 1024 * 1024  # 5 MB
    max_video_mb: int = 500  # biggest video an uploader may send (the demo uses screen recordings)
    tz_offset_minutes: int = 345  # Nepal is UTC+05:45; decides where "today" starts in the alerts-per-day chart


settings = Settings()
