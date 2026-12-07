import hmac
import time

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import login_user, logout_user

from extensions import db
from models import User
from services.two_factor import (
    TwoFactorEmailError,
    generate_code,
    hash_code,
    send_login_code,
)

auth = Blueprint("auth", __name__)

_PENDING_USER_KEY = "two_factor_user_id"
_CODE_HASH_KEY = "two_factor_code_hash"
_EXPIRES_AT_KEY = "two_factor_expires_at"
_ATTEMPTS_KEY = "two_factor_attempts"
_RESEND_AFTER_KEY = "two_factor_resend_after"


def _clear_two_factor_challenge() -> None:
    for key in (
        _PENDING_USER_KEY,
        _CODE_HASH_KEY,
        _EXPIRES_AT_KEY,
        _ATTEMPTS_KEY,
        _RESEND_AFTER_KEY,
    ):
        session.pop(key, None)


def _send_new_challenge(user_id: int) -> bool:
    code = generate_code()
    try:
        send_login_code(code)
    except TwoFactorEmailError:
        current_app.logger.exception("Could not send two-factor login code")
        _clear_two_factor_challenge()
        return False

    now = time.time()
    session[_PENDING_USER_KEY] = user_id
    session[_CODE_HASH_KEY] = hash_code(code)
    session[_EXPIRES_AT_KEY] = (
        now + current_app.config["TWO_FACTOR_CODE_TTL_SECONDS"]
    )
    session[_ATTEMPTS_KEY] = 0
    session[_RESEND_AFTER_KEY] = (
        now + current_app.config["TWO_FACTOR_RESEND_COOLDOWN_SECONDS"]
    )
    session.modified = True
    return True


def _has_pending_challenge() -> bool:
    return _PENDING_USER_KEY in session and _CODE_HASH_KEY in session


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = (
            User.query.filter_by(username=username).first()
            if len(username) <= 80
            else None
        )

        if user is not None and user.check_password(password):
            if not current_app.config["TWO_FACTOR_ENABLED"]:
                login_user(user)
                return redirect(url_for("main.index"))

            if (
                _has_pending_challenge()
                and session.get(_PENDING_USER_KEY) == user.id
                and time.time() < session.get(_EXPIRES_AT_KEY, 0)
            ):
                return redirect(url_for("auth.verify_two_factor"))

            if not _send_new_challenge(user.id):
                flash(
                    "De verificatiecode kon niet worden verstuurd. "
                    "Neem contact op met de beheerder.",
                    "error",
                )
            else:
                flash(
                    "Er is een verificatiecode naar je e-mailadres gestuurd.",
                    "success",
                )
                return redirect(url_for("auth.verify_two_factor"))
        else:
            flash("Ongeldige gebruikersnaam of wachtwoord.", "error")

    return render_template("auth/login.html")


@auth.route("/2fa", methods=["GET", "POST"])
def verify_two_factor():
    if not _has_pending_challenge():
        return redirect(url_for("auth.login"))

    expires_at = session.get(_EXPIRES_AT_KEY, 0)
    if time.time() >= expires_at:
        _clear_two_factor_challenge()
        flash("De verificatiecode is verlopen. Log opnieuw in.", "error")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        submitted_code = request.form.get("code", "").strip()
        expected_hash = session[_CODE_HASH_KEY]
        attempts = int(session.get(_ATTEMPTS_KEY, 0)) + 1
        session[_ATTEMPTS_KEY] = attempts

        if (
            len(submitted_code) == 6
            and submitted_code.isdigit()
            and hmac.compare_digest(hash_code(submitted_code), expected_hash)
        ):
            user = db.session.get(User, int(session[_PENDING_USER_KEY]))
            _clear_two_factor_challenge()
            if user is None:
                flash("Je account is niet meer beschikbaar. Log opnieuw in.", "error")
                return redirect(url_for("auth.login"))

            login_user(user)
            return redirect(url_for("main.index"))

        if attempts >= current_app.config["TWO_FACTOR_MAX_ATTEMPTS"]:
            _clear_two_factor_challenge()
            flash("Te veel onjuiste codes. Log opnieuw in.", "error")
            return redirect(url_for("auth.login"))

        flash("Ongeldige verificatiecode.", "error")

    resend_seconds = max(0, int(session.get(_RESEND_AFTER_KEY, 0) - time.time()))
    return render_template("auth/verify_2fa.html", resend_seconds=resend_seconds)


@auth.post("/2fa/resend")
def resend_two_factor():
    if not _has_pending_challenge():
        return redirect(url_for("auth.login"))

    if time.time() >= session.get(_EXPIRES_AT_KEY, 0):
        _clear_two_factor_challenge()
        flash("De verificatiecode is verlopen. Log opnieuw in.", "error")
        return redirect(url_for("auth.login"))

    if time.time() < session.get(_RESEND_AFTER_KEY, 0):
        flash("Wacht even voordat je een nieuwe code aanvraagt.", "error")
        return redirect(url_for("auth.verify_two_factor"))

    user_id = int(session[_PENDING_USER_KEY])
    if not _send_new_challenge(user_id):
        flash(
            "De nieuwe verificatiecode kon niet worden verstuurd. "
            "Probeer later opnieuw.",
            "error",
        )
        return redirect(url_for("auth.login"))

    flash("Er is een nieuwe verificatiecode verstuurd.", "success")
    return redirect(url_for("auth.verify_two_factor"))


@auth.post("/logout")
def logout():
    logout_user()
    _clear_two_factor_challenge()
    flash("Je bent uitgelogd.", "success")
    return redirect(url_for("auth.login"))
