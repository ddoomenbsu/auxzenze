import os

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///auxzenze.sqlite"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE")

    XSI_BASE_URL = os.getenv(
        "XSI_BASE_URL",
        "https://cai.voipit.nl/nl.cai.xsi-actions/v2.0/user/",
    )
    XSI_USER = os.getenv("XSI_USER")
    XSI_PASSWORD = os.getenv("XSI_PASSWORD")
    XSI_USER_ID = os.getenv("XSI_USER_ID")
    XSI_TIMEOUT_SECONDS = float(os.getenv("XSI_TIMEOUT_SECONDS", "10"))

    TWO_FACTOR_ENABLED = _env_bool("TWO_FACTOR_ENABLED", True)
    TWO_FACTOR_EMAIL = os.getenv("TWO_FACTOR_EMAIL", "").strip()
    TWO_FACTOR_CODE_TTL_SECONDS = int(
        os.getenv("TWO_FACTOR_CODE_TTL_SECONDS", "600")
    )
    TWO_FACTOR_RESEND_COOLDOWN_SECONDS = int(
        os.getenv("TWO_FACTOR_RESEND_COOLDOWN_SECONDS", "60")
    )
    TWO_FACTOR_MAX_ATTEMPTS = int(os.getenv("TWO_FACTOR_MAX_ATTEMPTS", "5"))

    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
    RESEND_FROM_EMAIL = os.getenv(
        "RESEND_FROM_EMAIL", "Auxzenze <onboarding@resend.dev>"
    ).strip()
    RESEND_BASE_URL = os.getenv(
        "RESEND_BASE_URL", "https://api.resend.com"
    ).rstrip("/")
    RESEND_TIMEOUT_SECONDS = float(os.getenv("RESEND_TIMEOUT_SECONDS", "10"))
