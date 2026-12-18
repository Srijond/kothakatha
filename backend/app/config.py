from pathlib import Path
from zoneinfo import ZoneInfo
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    database_url: str = "postgresql+psycopg://localhost:5432/kothakhata"
    test_database_url: str = "postgresql+psycopg://localhost:5432/kothakhata_test"
    redis_url: str = ""
    jwt_secret: str = ""
    jwt_hours: int = 72
    app_timezone: str = "Asia/Dhaka"
    frontend_origin: str = "http://localhost:3010"
    public_base_url: str = "http://localhost:8010"
    cookie_secure: bool = False
    job_secret: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    whatsapp_mode: str = "mock"
    meta_graph_api_version: str = "v22.0"
    meta_phone_number_id: str = ""
    meta_access_token: str = ""
    meta_app_secret: str = ""
    meta_webhook_verify_token: str = ""
    meta_template_reminder: str = "payment_reminder"
    meta_template_approval: str = "approval_request"
    storage_dir: Path = ROOT / "backend" / "storage"

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)

    @property
    def live(self) -> bool:
        return self.whatsapp_mode.lower() == "live"


settings = Settings()
if len(settings.jwt_secret) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters. Run: openssl rand -hex 32")
if settings.live and not (settings.meta_app_secret and settings.meta_access_token
                          and settings.meta_phone_number_id and settings.meta_webhook_verify_token):
    raise RuntimeError("WHATSAPP_MODE=live needs every META_* variable to be set")
