import hmac
import secrets
from hashlib import sha256

import requests
from flask import current_app


class TwoFactorEmailError(RuntimeError):
    pass


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(code: str) -> str:
    secret = current_app.secret_key
    if not isinstance(secret, (str, bytes)):
        raise RuntimeError("SECRET_KEY must be a string or bytes.")
    secret_bytes = secret.encode() if isinstance(secret, str) else secret
    return hmac.new(secret_bytes, code.encode(), sha256).hexdigest()


def send_login_code(code: str) -> None:
    api_key = current_app.config["RESEND_API_KEY"]
    recipient = current_app.config["TWO_FACTOR_EMAIL"]
    sender = current_app.config["RESEND_FROM_EMAIL"]
    if not api_key or not recipient or not sender:
        raise TwoFactorEmailError("Resend two-factor email is not configured.")

    try:
        response = requests.post(
            f"{current_app.config['RESEND_BASE_URL']}/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": sender,
                "to": [recipient],
                "subject": "Je inlogcode voor Auxzenze",
                "text": (
                    "Gebruik deze code om in te loggen bij Auxzenze: "
                    f"{code}\n\n"
                    f"De code verloopt over "
                    f"{current_app.config['TWO_FACTOR_CODE_TTL_SECONDS'] // 60} "
                    "minuten."
                ),
            },
            timeout=current_app.config["RESEND_TIMEOUT_SECONDS"],
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise TwoFactorEmailError("Resend could not send the login code.") from exc
