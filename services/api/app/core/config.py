from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or root .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SSN SNUC Tickets"
    APP_SLUG: str = "ssnsnuc-tickets"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"

    JWT_SECRET_KEY: str = "dev-only-change-this-to-a-64-char-random-secret-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATABASE_URL: str = "postgresql+asyncpg://ssnsnuc:ssnsnuc_dev_password@localhost:5433/ssnsnuc_tickets"
    DATABASE_URL_SYNC: str = "postgresql+psycopg://ssnsnuc:ssnsnuc_dev_password@localhost:5433/ssnsnuc_tickets"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin_dev"
    S3_BUCKET_PUBLIC: str = "ssnsnuc-public"
    S3_BUCKET_PRIVATE: str = "ssnsnuc-private"
    S3_REGION: str = "ap-south-1"
    S3_PUBLIC_BASE_URL: str = "http://localhost:9000/ssnsnuc-public"

    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@ssnsnuc.local"
    SMTP_FROM_NAME: str = "SSN SNUC Tickets"
    SMTP_ENABLED: bool = True
    SMTP_USE_TLS: bool = False
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 10
    SMTP_MAX_RETRIES: int = 2

    GOOGLE_OAUTH_ENABLED: bool = True
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"

    OTP_LENGTH: int = 6
    OTP_EXPIRY_SECONDS: int = 300
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_ATTEMPTS: int = 5
    OTP_MAX_RESENDS_PER_HOUR: int = 5
    REGISTRATION_TOKEN_EXPIRY_SECONDS: int = 600
    STUDENT_ALLOWED_EMAIL_DOMAINS: str = "gmail.com"
    OTP_HMAC_SECRET: str = ""

    WEB_URL: str = "http://localhost:3000"
    STUDENT_WEB_URL: str = "http://localhost:3000"
    ADMIN_WEB_URL: str = "http://localhost:3000"

    @property
    def allowed_student_domains_list(self) -> List[str]:
        return [d.strip().lower() for d in self.STUDENT_ALLOWED_EMAIL_DOMAINS.split(",") if d.strip()]

    UNPAID_RESERVATION_MINUTES: int = 15
    VERIFICATION_OVERDUE_HOURS: int = 24
    ALLOW_DEV_MERCHANT_CONFIG: bool = True
    DEV_MERCHANT_NAME: str = "SSN Lakshya Demo Merchant"
    DEV_MERCHANT_UPI_ID: str = "lakshya.demo@okicici"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_env(cls, value: str) -> str:
        allowed = {"development", "testing", "staging", "production"}
        lowered = value.lower()
        if lowered not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {allowed}")
        return lowered


@lru_cache
def get_settings() -> Settings:
    return Settings()
