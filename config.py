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
