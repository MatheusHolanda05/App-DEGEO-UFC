import os
import re


def _bool(name, default="0"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


class Settings:
    def __init__(self):
        url = os.getenv("DATABASE_URL", "sqlite:///./degeo.db")
        # Render/Heroku entregam "postgres://"; SQLAlchemy + psycopg3 querem "postgresql+psycopg://"
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        # O pooler (PgBouncer) do Neon nao suporta channel_binding; remover evita falha/travamento
        url = re.sub(r"([?&])channel_binding=[^&]*(&|$)", lambda m: m.group(1) if m.group(2) else "", url).rstrip("?&")
        self.database_url = url
        self.secret_key = os.getenv("SECRET_KEY", "")
        self.token_days = int(os.getenv("TOKEN_DAYS", "30"))
        self.professor_invite_code = os.getenv("PROFESSOR_INVITE_CODE", "")
        self.brevo_api_key = os.getenv("BREVO_API_KEY", "")
        self.email_from = os.getenv("EMAIL_FROM", "")
        self.email_from_name = os.getenv("EMAIL_FROM_NAME", "DEGEO UFC")
        self.smtp_host = os.getenv("SMTP_HOST", "")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.upload_dir = os.getenv("UPLOAD_DIR", "./uploads")
        self.s3_bucket = os.getenv("S3_BUCKET", "")
        self.s3_endpoint_url = os.getenv("S3_ENDPOINT_URL", "") or None
        self.s3_access_key_id = os.getenv("S3_ACCESS_KEY_ID", "")
        self.s3_secret_access_key = os.getenv("S3_SECRET_ACCESS_KEY", "")
        self.firebase_credentials_json = os.getenv("FIREBASE_CREDENTIALS_JSON", "")
        self.enable_scraper = _bool("ENABLE_SCRAPER", "1")
        self.scraper_interval_minutes = int(os.getenv("SCRAPER_INTERVAL_MINUTES", "10"))
        self.max_upload_bytes = int(os.getenv("MAX_UPLOAD_MB", "100")) * 1024 * 1024


settings = Settings()
